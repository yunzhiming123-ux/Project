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

app = FastAPI()

# 允许跨域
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

# --- 同步持久化函数：用于后台任务 ---
def save_result_to_disk(json_path, data):
    """将分析结果异步写入磁盘，不阻塞主逻辑回包"""
    with open(json_path, "w", encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False)
    print(f"I/O 并行化：结果已成功写入 {json_path}")

# --- 核心推理引擎 ---
def run_dual_inference_sync(video_path):
    """
    同步执行双路推理。
    注：作为 CPU/GPU 密集型任务，它将在 asyncio.to_thread 中运行。
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened(): 
        return None, None, 0, 0, 0
    
    fps = cap.get(cv2.CAP_PROP_FPS)
    base_frames, dyn_frames = [], []
    last_frame_gray = None
    last_boxes = []
    frame_count = 0
    
    total_baseline_time = 0
    total_dynamic_time = 0
    
    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
        
        # 1. Baseline 推理分支
        t_base_start = time.time()
        results = model(frame, conf=0.25, verbose=False)
        total_baseline_time += (time.time() - t_base_start)

        current_boxes = []
        for r in results:
            for box in r.boxes:
                current_boxes.append({
                    "bbox": [int(c) for c in box.xyxy[0].tolist()],
                    "conf": float(box.conf),
                    "class": model.names[int(box.cls)]
                })
        base_frames.append(current_boxes)

        # 2. Dynamic 推理分支 (像素差分策略)
        t_dyn_start = time.time()
        do_detect = True
        
        # 简单帧差算法
        if frame_count % 5 != 0 and last_frame_gray is not None:
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            diff = cv2.absdiff(gray, last_frame_gray)
            # 变化像素占比低于 3% 则使用缓存
            if np.count_nonzero(cv2.threshold(diff, 25, 255, cv2.THRESH_BINARY)[1]) / diff.size < 0.03:
                do_detect = False
            last_frame_gray = gray
        else:
            last_frame_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)

        if do_detect:
            # 重新推理
            res_dyn = model(frame, conf=0.25, verbose=False)
            current_dyn_boxes = []
            for r in res_dyn:
                for box in r.boxes:
                    current_dyn_boxes.append({
                        "bbox": [int(c) for c in box.xyxy[0].tolist()],
                        "conf": float(box.conf),
                        "class": model.names[int(box.cls)],
                        "source": "inference"
                    })
            dyn_frames.append(current_dyn_boxes)
            last_boxes = current_dyn_boxes
        else:
            # 引用缓存
            cache_boxes = copy.deepcopy(last_boxes)
            for b in cache_boxes: b["source"] = "cache"
            dyn_frames.append(cache_boxes)
        
        total_dynamic_time += (time.time() - t_dyn_start)
        frame_count += 1

    cap.release()
    return base_frames, dyn_frames, fps, total_baseline_time, total_dynamic_time

# --- API 接口 ---

@app.get("/api/video/list")
async def get_list():
    return [f for f in os.listdir(UPLOAD_DIR) if f.lower().endswith(('.mp4', '.avi', '.mov'))]

@app.post("/api/video/upload")
async def upload_video(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    file_path = UPLOAD_DIR / file.filename
    # 使用线程池处理文件写入，避免上传大文件阻塞事件循环
    await asyncio.to_thread(lambda: shutil.copyfileobj(file.file, open(file_path, "wb")))
    return await process_video(file.filename, background_tasks)

@app.post("/api/video/process")
async def process_video(fileName: str, background_tasks: BackgroundTasks):
    if not fileName or fileName == "[object Object]":
        raise HTTPException(status_code=400, detail="文件名非法")

    json_path = RESULT_DIR / f"{fileName}.json"
    
    # 命中缓存直接返回
    if json_path.exists():
        return await asyncio.to_thread(lambda: json.load(open(json_path, "r")))

    video_path = str(UPLOAD_DIR / fileName)
    if not os.path.exists(video_path):
        raise HTTPException(status_code=404, detail="视频文件不存在")

    # 【关键优化 1】：在独立线程中跑推理，不阻塞 FastAPI 主线程
    base_f, dyn_f, fps, b_time, d_time = await asyncio.to_thread(run_dual_inference_sync, video_path)
    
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
        "frames": base_f 
    }

    # 【关键优化 2】：写盘并行化。利用 BackgroundTasks 在回包后异步写盘
    # 此时用户已经拿到了数据，磁盘 I/O 不再计入用户的“等待时间”
    background_tasks.add_task(save_result_to_disk, json_path, response_data)

    return response_data

@app.get("/api/video/history")
async def get_history():
    history_list = []
    # 历史记录解析也建议放在线程池，防止大量 JSON 解析导致卡顿
    def parse_history():
        items = []
        for json_file in RESULT_DIR.glob("*.json"):
            try:
                with open(json_file, "r") as f:
                    data = json.load(f)
                    total_objs = sum(len(frame) for frame in data["baseline"]["frames"])
                    duration = round(data["totalFrames"] / data["fps"], 1) if data["fps"] > 0 else 0
                    all_classes = [obj["class"] for frame in data["baseline"]["frames"] for obj in frame]
                    top_cats = Counter(all_classes).most_common(3)

                    items.append({
                        "fileName": json_file.stem,
                        "analysisDate": os.path.getmtime(json_file),
                        "duration": duration,
                        "totalObjects": total_objs,
                        "topCategories": top_cats,
                        "speedup": round(data["dynamic"]["fps"] / data["baseline"]["fps"], 2) if data["baseline"]["fps"] > 0 else 1
                    })
            except: continue
        return items

    history_list = await asyncio.to_thread(parse_history)
    return sorted(history_list, key=lambda x: x["analysisDate"], reverse=True)

@app.delete("/api/video/{fileName}")
async def delete_video(fileName: str):
    (UPLOAD_DIR / fileName).unlink(missing_ok=True)
    (RESULT_DIR / f"{fileName}.json").unlink(missing_ok=True)
    return {"status": "deleted"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)