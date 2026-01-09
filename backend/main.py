import os
import cv2
import json
import shutil
from fastapi import FastAPI, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from ultralytics import YOLO
from pathlib import Path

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
RESULT_DIR = BASE_DIR / "results" # 仅存放 JSON 缓存
UPLOAD_DIR.mkdir(exist_ok=True)
RESULT_DIR.mkdir(exist_ok=True)

# 加载权重
model = YOLO(BASE_DIR / "models" / "best.pt")

# 【关键点】挂载 uploads 目录，前端才能通过 http://.../uploads/xxx.mp4 看到视频
app.mount("/uploads", StaticFiles(directory=str(UPLOAD_DIR)), name="uploads")

@app.get("/api/video/list")
async def get_list():
    # 过滤隐藏文件，只返回视频
    files = [f for f in os.listdir(UPLOAD_DIR) if f.lower().endswith(('.mp4', '.avi', '.mov'))]
    return files

@app.post("/api/video/upload")
async def upload_video(file: UploadFile = File(...)):
    file_path = UPLOAD_DIR / file.filename
    # 保存上传的文件
    with open(file_path, "wb") as buffer:
        shutil.copyfileobj(file.file, buffer)
    # 上传成功后立即触发分析
    return await process_video(file.filename)

@app.post("/api/video/process")
async def process_video(fileName: str):
    json_path = RESULT_DIR / f"{fileName}.json"
    
    # 1. 检查缓存
    if json_path.exists():
        with open(json_path, "r") as f:
            return json.load(f)

    # 2. 如果没缓存，开始分析 uploads 里的原片
    video_path = str(UPLOAD_DIR / fileName)
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        return {"error": "无法读取视频文件"}
        
    fps = cap.get(cv2.CAP_PROP_FPS)
    frames_results = []
    
    while cap.isOpened():
        success, frame = cap.read()
        if not success: break
        
        # YOLO 推理
        results = model(frame, conf=0.25)
        current_frame_boxes = []
        for r in results:
            for box in r.boxes:
                current_frame_boxes.append({
                    "bbox": [int(c) for c in box.xyxy[0].tolist()],
                    "conf": float(box.conf),
                    "class": model.names[int(box.cls)]
                })
        frames_results.append(current_frame_boxes)
    
    cap.release()

    # 封装数据：视频地址直接指向 /uploads/
    response_data = {
        "videoUrl": f"http://localhost:9090/uploads/{fileName}",
        "frames": frames_results,
        "fps": fps
    }

    # 保存 JSON 缓存
    with open(json_path, "w") as f:
        json.dump(response_data, f)

    return response_data

# 物理删除接口（对应前端 confirmDelete）
@app.delete("/api/video/{fileName}")
async def delete_video(fileName: str):
    v_path = UPLOAD_DIR / fileName
    j_path = RESULT_DIR / f"{fileName}.json"
    if v_path.exists(): v_path.unlink()
    if j_path.exists(): j_path.unlink()
    return {"status": "deleted"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9090)