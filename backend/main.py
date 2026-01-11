import os
import cv2
import json
import shutil
import time
import numpy as np
from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO
from pathlib import Path
import copy

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# 路径配置
BASE_DIR = Path(__file__).resolve().parent
UPLOAD_DIR = BASE_DIR / "uploads"
RESULT_DIR = BASE_DIR / "results"
UPLOAD_DIR.mkdir(exist_ok=True)
RESULT_DIR.mkdir(exist_ok=True)

# 加载模型
model = YOLO(BASE_DIR / "models" / "best.pt")

app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

# --- 辅助工具：双路推理逻辑 ---
def run_dual_inference(video_path):
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened(): return None, None, 0, 0, 0
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    base_frames, dyn_frames = [], []
    last_frame_gray = None
    last_boxes = []
    frame_count = 0
    
    # --- 分别计时 ---
    t_baseline_start = time.time()
    
    # 为了公平对比，我们需要先跑一次完整的标准推理计时
    # 或者在循环里累计时间
    total_baseline_time = 0
    total_dynamic_time = 0
    
    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
        
        # --- 1. 计算 Baseline 时间 ---
        t_base_start = time.time()
        results = model(frame, conf=0.25, verbose=False)
        total_baseline_time += (time.time() - t_base_start) # 仅统计推理时间

        # 整理数据用于前端显示
        current_boxes = []
        for r in results:
            for box in r.boxes:
                current_boxes.append({
                    "bbox": [int(c) for c in box.xyxy[0].tolist()],
                    "conf": float(box.conf),
                    "class": model.names[int(box.cls)]
                })
        base_frames.append(current_boxes)

        # --- 2. 计算 Dynamic 时间 ---
        t_dyn_start = time.time()
        
        # 逻辑判断（像素差分）
        do_detect = True
        if frame_count % 5 != 0 and last_frame_gray is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            diff = cv2.absdiff(gray, last_frame_gray)
            if np.count_nonzero(cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]) / diff.size < 0.03:
                do_detect = False
            last_frame_gray = gray
        else:
            last_frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        if do_detect:
            # 推理模式
            results = model(frame, conf=0.25, verbose=False) 
            current_boxes = []
            for r in results:
                for box in r.boxes:
                    current_boxes.append({
                        "bbox": [int(c) for c in box.xyxy[0].tolist()],
                        "conf": float(box.conf),
                        "class": model.names[int(box.cls)],
                        "source": "inference"  # 标记来源
                    })
            dyn_frames.append(current_boxes)
            last_boxes = current_boxes # 更新缓存
        else:
            # 缓存模式：深度拷贝上一帧的结果，并修改标记
            cache_boxes = copy.deepcopy(last_boxes)
            for b in cache_boxes:
                b["source"] = "cache"
            dyn_frames.append(cache_boxes)
        
        # 这一行统计了：(OpenCV差分时间) + (如果有的话，模型推理时间)
        total_dynamic_time += (time.time() - t_dyn_start)
        
        frame_count += 1

    cap.release()
    return base_frames, dyn_frames, fps, total_baseline_time, total_dynamic_time

# --- API 接口 ---

@app.get("/api/video/list")
async def get_list():
    # 恢复原样：只返回文件名字符串列表，防止前端 [object Object] 错误
    return [f for f in os.listdir(UPLOAD_DIR) if f.lower().endswith(('.mp4', '.avi', '.mov'))]

@app.post("/api/video/upload")
async def upload_video(file: UploadFile = File(...)):
    file_path = UPLOAD_DIR / file.filename
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    return await process_video(file.filename)

@app.post("/api/video/process")
async def process_video(fileName: str):
    # 彻底杜绝前端传参错误
    if not fileName or fileName == "[object Object]":
        raise HTTPException(status_code=400, detail="Invalid fileName")

    json_path = RESULT_DIR / f"{fileName}.json"
    if json_path.exists():
        with open(json_path, "r") as f: return json.load(f)

    video_path = str(UPLOAD_DIR / fileName)
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="File not found")

    base_f, dyn_f, fps, b_time, d_time = run_dual_inference(video_path)
    
    # 封装返回结构
    response_data = {
        "videoUrl": f"http://localhost:8000/uploads/{fileName}",
        "fps": fps,
        "totalFrames": len(base_f),
        "baseline": {
            "frames": base_f,
            "fps": round(len(base_f)/b_time, 2) if b_time > 0 else 0,
            "time": round(b_time, 2)
        },
        "dynamic": {
            "frames": dyn_f,
            "fps": round(len(dyn_f)/d_time, 2) if d_time > 0 else 0,
            "time": round(d_time, 2)
        },
        # 兼容旧版前端：如果前端还在用旧的 data.frames
        "frames": base_f 
    }

    with open(json_path, "w") as f:
        json.dump(response_data, f)
    return response_data

@app.get("/api/video/history")
async def get_history():
    history_list = []
    for json_file in RESULT_DIR.glob("*.json"):
        try:
            with open(json_file, "r") as f:
                data = json.load(f)
                
                # --- 核心逻辑：提取前端 History.vue 缺失的字段 ---
                # 1. 计算检出目标总数
                total_objs = sum(len(frame) for frame in data["baseline"]["frames"])
                
                # 2. 计算视频时长 (总帧数 / FPS)
                duration = round(data["totalFrames"] / data["fps"], 1) if data["fps"] > 0 else 0
                
                # 3. 统计 Top 类别 (例如取前 3 名)
                all_classes = [obj["class"] for frame in data["baseline"]["frames"] for obj in frame]
                from collections import Counter
                top_cats = Counter(all_classes).most_common(3) # 返回格式如 [('car', 10), ('pedestrian', 5)]

                history_list.append({
                    "fileName": json_file.stem,
                    "analysisDate": os.path.getmtime(json_file),
                    "duration": duration,                 # 对齐前端 prop="duration"
                    "totalObjects": total_objs,           # 对齐前端 prop="totalObjects"
                    "topCategories": top_cats,            # 对齐前端 scope.row.topCategories
                    "speedup": round(data["dynamic"]["fps"] / data["baseline"]["fps"], 2) if "baseline" in data else 1
                })
        except Exception as e:
            print(f"Error parsing {json_file}: {e}")
            continue
    return sorted(history_list, key=lambda x: x["analysisDate"], reverse=True)

@app.delete("/api/video/{fileName}")
async def delete_video(fileName: str):
    (UPLOAD_DIR / fileName).unlink(missing_ok=True)
    (RESULT_DIR / f"{fileName}.json").unlink(missing_ok=True)
    return {"status": "deleted"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)