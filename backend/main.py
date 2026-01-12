import os
import cv2
import json
import shutil
import time
import numpy as np
import asyncio
import copy
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO
from pathlib import Path
from collections import Counter

# 修改点：更稳健的 SAHI 导入方式
try:
    from sahi import AutoDetectionModel
    from sahi.predict import get_sliced_prediction
    SAHI_AVAILABLE = True
except ImportError:
    SAHI_AVAILABLE = False
    print("警告：SAHI 未能正确加载，切片检测功能将失效。请运行 pip install sahi")

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
RESULT_DIR = BASE_DIR / "results"
UPLOAD_DIR.mkdir(exist_ok=True)
RESULT_DIR.mkdir(exist_ok=True)

# 1. 加载原生 YOLO 模型
model = YOLO(BASE_DIR / "models" / "best.pt")

# 2. 封装 SAHI 检测模型
sahi_model = None
if SAHI_AVAILABLE:
    try:
        # 兼容最新版 SAHI 的工厂方法
        sahi_model = AutoDetectionModel.from_model_type(
            model_type="yolov8",
            model_path=str(BASE_DIR / "models" / "best.pt"),
            confidence_threshold=0.25,
            device="cuda:0" # 若无显卡请改为 "cpu"
        )
    except Exception as e:
        print(f"SAHI 模型初始化失败: {e}")
        SAHI_AVAILABLE = False

app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

def save_result_to_disk(json_path, data):
    with open(json_path, "w", encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"磁盘后台写入完成: {json_path}")

def run_dual_inference_sync(video_path):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened(): 
        return None, None, 0, 0, 0
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    
    base_frames, dyn_frames = [], []
    last_frame_gray = None
    last_boxes = []
    frame_count = 0
    total_baseline_time = 0
    total_dynamic_time = 0
    
    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
        
        # --- Baseline 推理 ---
        t_base_start = time.time()
        results = model(frame, conf=0.25, verbose=False)
        
        current_frame_results = []
        for r in results:
            for box in r.boxes:
                current_frame_results.append({
                    "bbox": [int(c) for c in box.xyxy[0].tolist()],
                    "conf": float(box.conf),
                    "class": model.names[int(box.cls)]
                })
        
        # SAHI 触发逻辑
        if SAHI_AVAILABLE and len(current_frame_results) > 40 and (width * height >= 1920 * 1080):
            sahi_res = get_sliced_prediction(
                frame,
                sahi_model,
                slice_height=512,
                slice_width=512,
                overlap_height_ratio=0.2,
                overlap_width_ratio=0.2,
                verbose=0
            )
            current_frame_results = []
            for obj in sahi_res.object_prediction_list:
                current_frame_results.append({
                    "bbox": [round(x, 2) for x in obj.bbox.to_xyxy()],
                    "class": obj.category.name,
                    "conf": round(obj.score.value, 2),
                    "is_sahi": True 
                })
        
        base_frames.append(current_frame_results)
        total_baseline_time += (time.time() - t_base_start)

        # --- Dynamic 推理 (差分缓存) ---
        t_dyn_start = time.time()
        do_detect = True

        # 1. 频率控制：每 5 帧强制进行一次物理检测，其余帧进入差分判断
        if frame_count % 5 != 0 and last_frame_gray is not None:
            # 2. 图像预处理：转为灰度图
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            # 3. 差分计算：计算当前帧与上一帧的像素差异
            diff = cv2.absdiff(gray, last_frame_gray)
            # 4. 阈值判断：若变化像素占比小于 3% (0.03)，则认为画面是静止的
            if np.count_nonzero(cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]) / diff.size < 0.03:
                do_detect = False # 标记本帧不需要调用 YOLO 模型
            last_frame_gray = gray
        else:
            last_frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        # 5. 执行策略
        if do_detect:
            # 画面变化大：执行真实推理并更新缓存
            dyn_frames.append(current_frame_results)
            last_boxes = current_frame_results
        else:
            # 画面变化小：直接重用上一帧的检测框 (Cache Reuse)
            cache_boxes = copy.deepcopy(last_boxes)
            for b in cache_boxes: b["source"] = "cache" # 标记来源为缓存，方便前端区分渲染
            dyn_frames.append(cache_boxes)
        
        total_dynamic_time += (time.time() - t_dyn_start)
        frame_count += 1

    cap.release()
    return base_frames, dyn_frames, fps, total_baseline_time, total_dynamic_time

@app.get("/api/video/list")
async def get_list():
    return [f for f in os.listdir(UPLOAD_DIR) if f.lower().endswith(('.mp4', '.avi', '.mov'))]

@app.post("/api/video/upload")
async def upload_video(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    file_path = UPLOAD_DIR / file.filename
    await asyncio.to_thread(lambda: shutil.copyfileobj(file.file, open(file_path, "wb")))
    return await process_video(file.filename, background_tasks)

@app.post("/api/video/process")
async def process_video(fileName: str, background_tasks: BackgroundTasks):
    if not fileName or fileName == "[object Object]":
        raise HTTPException(status_code=400, detail="文件名非法")
    json_path = RESULT_DIR / f"{fileName}.json"
    if json_path.exists():
        return await asyncio.to_thread(lambda: json.load(open(json_path, "r")))
    video_path = str(UPLOAD_DIR / fileName)
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    base_f, dyn_f, fps, b_time, d_time = await asyncio.to_thread(run_dual_inference_sync, video_path)
    response_data = {
        "videoUrl": f"http://localhost:8000/uploads/{fileName}",
        "fps": fps,
        "totalFrames": len(base_f),
        "baseline": {"frames": base_f, "fps": round(len(base_f)/b_time, 2) if b_time > 0 else 0, "time": round(b_time, 2)},
        "dynamic": {"frames": dyn_f, "fps": round(len(dyn_f)/d_time, 2) if d_time > 0 else 0, "time": round(d_time, 2)},
        "frames": base_f 
    }
    background_tasks.add_task(save_result_to_disk, json_path, response_data)
    return response_data

@app.get("/api/video/history")
async def get_history():
    def parse_history():
        items = []
        for json_file in RESULT_DIR.glob("*.json"):
            try:
                with open(json_file, "r") as f:
                    data = json.load(f)
                    all_classes = [obj["class"] for frame in data["baseline"]["frames"] for obj in frame]
                    items.append({
                        "fileName": json_file.stem,
                        "analysisDate": os.path.getmtime(json_file),
                        "duration": round(data["totalFrames"] / data["fps"], 1) if data["fps"] > 0 else 0,
                        "totalObjects": len(all_classes),
                        "topCategories": Counter(all_classes).most_common(10),
                        "speedup": round(data["dynamic"]["fps"] / data["baseline"]["fps"], 2) if data["baseline"]["fps"] > 0 else 1
                    })
            except: continue
        return items
    return sorted(await asyncio.to_thread(parse_history), key=lambda x: x["analysisDate"], reverse=True)

@app.delete("/api/video/{fileName}")
async def delete_video(fileName: str):
    (UPLOAD_DIR / fileName).unlink(missing_ok=True)
    (RESULT_DIR / f"{fileName}.json").unlink(missing_ok=True)
    return {"status": "deleted"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)