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

@app.get("/api/video/history")
async def get_history():
    history_list = []
    # 遍历 results 目录下所有的 .json 分析结果
    for json_file in RESULT_DIR.glob("*.json"):
        try:
            with open(json_file, "r") as f:
                data = json.load(f)
                
                # 计算一些基础统计量
                file_name = json_file.stem # 原始文件名
                total_frames = len(data.get("frames", []))
                fps = data.get("fps", 1)
                duration = round(total_frames / fps, 2) if fps > 0 else 0
                
                # 统计检测到的目标总数和类别
                all_objects = [box["class"] for frame in data.get("frames", []) for box in frame]
                object_counts = {}
                for obj in all_objects:
                    object_counts[obj] = object_counts.get(obj, 0) + 1

                history_list.append({
                    "fileName": file_name,
                    "videoUrl": data.get("videoUrl"),
                    "duration": f"{duration}s",
                    "totalObjects": len(all_objects),
                    "analysisDate": os.path.getmtime(json_file), # 使用文件修改时间作为分析时间
                    "topCategories": sorted(object_counts.items(), key=lambda x: x[1], reverse=True)[:3]
                })
        except Exception as e:
            print(f"解析 {json_file} 出错: {e}")
            
    # 按时间倒序排列
    history_list.sort(key=lambda x: x["analysisDate"], reverse=True)
    return history_list

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=9090)