from fastapi import FastAPI, File, UploadFile, Depends, WebSocket, WebSocketDisconnect, Form
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from dotenv import load_dotenv
from dashscope.audio.asr import Recognition, RecognitionCallback, RecognitionResult
from sqlalchemy.orm import Session
from app.models.database import get_db, engine
from app.models import models
from app.models.models import Conversation, Material, Scene
from app.utils.ali_bailian import AliBaiLian
from app.utils.file_parser import FileParser
from app.utils.vector_store import VectorStore
import asyncio
import json
import os
import queue
import re
import threading
import wave
import uuid
import numpy as np
from datetime import datetime

load_dotenv()
models.Base.metadata.create_all(bind=engine)

app = FastAPI(title="智能对话辅助驾驶系统", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STORAGE_PATH = os.getenv("STORAGE_PATH", "./storage")
os.makedirs(STORAGE_PATH, exist_ok=True)
os.makedirs(os.path.join(STORAGE_PATH, "materials"), exist_ok=True)
os.makedirs(os.path.join(STORAGE_PATH, "audios"), exist_ok=True)
os.makedirs(os.path.join(STORAGE_PATH, "vectors"), exist_ok=True)
app.mount("/storage", StaticFiles(directory=STORAGE_PATH), name="storage")

SCENE_FALLBACKS = {
    1: {
        "id": 1,
        "name": "技术面试",
        "description": "技术岗位面试场景，自动生成专业技术问题",
        "preset_config": {"preference": "deep", "dimensions": {"technical": 0.6, "communication": 0.2, "logic": 0.2}},
        "is_preset": 1,
    },
    2: {
        "id": 2,
        "name": "HR面试",
        "description": "人力资源面试场景，考察综合素质、稳定性",
        "preset_config": {"preference": "friendly", "dimensions": {"character": 0.3, "stability": 0.3, "communication": 0.4}},
        "is_preset": 1,
    },
    3: {
        "id": 3,
        "name": "商务洽谈",
        "description": "商务沟通、客户谈判，辅助生成沟通策略",
        "preset_config": {"preference": "expand", "dimensions": {"demand_match": 0.5, "communication": 0.3, "cooperation_intent": 0.2}},
        "is_preset": 1,
    },
}

DIMENSION_NAMES = {
    "technical": "技术能力",
    "communication": "沟通表达",
    "logic": "逻辑思维",
    "learning": "学习能力",
    "stability": "稳定性",
    "character": "性格匹配",
    "demand_match": "需求匹配",
    "cooperation_intent": "合作意向",
}


class ConnectionManager:
    def __init__(self):
        self.active_connections: dict[int, WebSocket] = {}

    async def connect(self, websocket: WebSocket, conversation_id: int):
        await websocket.accept()
        self.active_connections[conversation_id] = websocket

    def disconnect(self, conversation_id: int):
        if conversation_id in self.active_connections:
            del self.active_connections[conversation_id]

    async def send_message(self, message: dict, conversation_id: int):
        if conversation_id in self.active_connections:
            await self.active_connections[conversation_id].send_json(message)
manager = ConnectionManager()


class RealtimeASRCallback(RecognitionCallback):
    def __init__(self, result_queue):
        self.result_queue = result_queue

    def on_open(self):
        self.result_queue.put({"type": "asr_status", "status": "opened"})

    def on_complete(self):
        self.result_queue.put({"type": "asr_status", "status": "complete"})

    def on_error(self, result):
        self.result_queue.put({
            "type": "asr_error",
            "code": getattr(result, "code", ""),
            "message": getattr(result, "message", str(result)),
        })

    def on_close(self):
        self.result_queue.put({"type": "asr_status", "status": "closed"})

    def on_event(self, result):
        sentence = result.get_sentence() if hasattr(result, "get_sentence") else None
        if not sentence:
            return
        print(f"ASR原始sentence: {json.dumps(sentence, ensure_ascii=False)}")
        text = sentence.get("text") or sentence.get("sentence") or ""
        if not text:
            return
        self.result_queue.put({
            "type": "asr_result",
            "text": text,
            "is_final": RecognitionResult.is_sentence_end(sentence),
            "sentence": sentence,
        })

def prepare_audio_for_asr(audio_path: str):
    """检测音频音量，过滤静音并对低音量片段做归一化放大。"""
    try:
        with wave.open(audio_path, "rb") as wav_file:
            channels = wav_file.getnchannels()
            sample_width = wav_file.getsampwidth()
            frame_rate = wav_file.getframerate()
            frames = wav_file.readframes(wav_file.getnframes())
        if not frames or sample_width != 2:
            return audio_path, {"rms": 0, "peak": 0, "duration": 0, "normalized": False}
        audio = np.frombuffer(frames, dtype=np.int16)
        if channels > 1:
            audio = audio.reshape(-1, channels).mean(axis=1).astype(np.int16)
        duration = len(audio) / max(1, frame_rate)
        rms = float(np.sqrt(np.mean(audio.astype(np.float64) ** 2))) if len(audio) else 0
        peak = int(np.max(np.abs(audio))) if len(audio) else 0
        if rms < 20 and peak < 200:
            return audio_path, {"rms": round(rms, 2), "peak": peak, "duration": round(duration, 2), "normalized": False, "silent": True}
        normalized = False
        if 0 < rms < 1200:
            factor = min(18.0, 2200.0 / rms)
            audio = np.clip(audio.astype(np.float64) * factor, -32768, 32767).astype(np.int16)
            normalized = True
        if frame_rate != 16000:
            old_indices = np.arange(len(audio))
            new_length = int(len(audio) * 16000 / frame_rate)
            new_indices = np.linspace(0, len(audio) - 1, new_length)
            audio = np.interp(new_indices, old_indices, audio).astype(np.int16)
            frame_rate = 16000
            normalized = True
        if normalized or channels > 1:
            normalized_path = audio_path.replace(".wav", ".asr.wav")
            with wave.open(normalized_path, "wb") as out:
                out.setnchannels(1)
                out.setsampwidth(sample_width)
                out.setframerate(frame_rate)
                out.writeframes(audio.tobytes())
            return normalized_path, {"rms": round(rms, 2), "peak": peak, "duration": round(duration, 2), "normalized": True, "silent": False}
        return audio_path, {"rms": round(rms, 2), "peak": peak, "duration": round(duration, 2), "normalized": False, "silent": False}
    except Exception as e:
        print(f"音频预处理失败: {e}")
        return audio_path, {"rms": 0, "peak": 0, "duration": 0, "normalized": False}


def parse_json_maybe(value, default=None):
    if value is None:
        return default
    if isinstance(value, (dict, list)):
        return value
    try:
        return json.loads(value)
    except Exception:
        return default


def parse_ai_json(text, default):
    if not text:
        return default
    cleaned = str(text).strip()
    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned)
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except Exception:
        match = re.search(r"\{.*\}", cleaned, re.S)
        if match:
            try:
                return json.loads(match.group(0))
            except Exception:
                pass
    return default


def scene_to_dict(scene):
    if scene:
        return {
            "id": scene.id,
            "name": scene.name,
            "description": scene.description,
            "preset_config": parse_json_maybe(scene.preset_config, {}),
            "is_preset": scene.is_preset,
        }
    return None


def get_scene_info(db: Session, scene_id: int):
    scene = db.query(Scene).filter(Scene.id == scene_id).first()
    return scene_to_dict(scene) or SCENE_FALLBACKS.get(int(scene_id), SCENE_FALLBACKS[1])


def serialize_datetime(value):
    if not value:
        return None
    return value.strftime("%Y-%m-%d %H:%M:%S")


def calculate_duration(start, end):
    if not start:
        return "00:00"
    delta = (end or datetime.now()) - start
    total_seconds = max(0, int(delta.total_seconds()))
    minutes = total_seconds // 60
    seconds = total_seconds % 60
    if minutes >= 60:
        return f"{minutes // 60}小时{minutes % 60}分钟"
    return f"{minutes:02d}:{seconds:02d}"


def load_material_text(material: Material, limit=3000):
    try:
        if material.file_type == "pdf":
            from PyPDF2 import PdfReader
            reader = PdfReader(material.file_path)
            text = "\n".join((page.extract_text() or "") for page in reader.pages[:5])
        elif material.file_type == "docx":
            from docx import Document
            doc = Document(material.file_path)
            text = "\n".join(para.text for para in doc.paragraphs[:80])
        else:
            with open(material.file_path, "r", encoding="utf-8", errors="ignore") as f:
                text = f.read()
        return text[:limit]
    except Exception as e:
        print(f"读取资料失败: {e}")
        return ""


def get_material_context(db: Session, conversation: Conversation, query: str = "", limit=5000):
    material_ids = parse_json_maybe(conversation.material_ids, []) or []
    contexts = []
    for material_id in material_ids:
        material = db.query(Material).filter(Material.id == material_id).first()
        if not material:
            continue
        if query and material.vector_index_path:
            try:
                contexts.extend(VectorStore(material.vector_index_path).search(query, top_k=3))
            except Exception as e:
                print(f"向量检索失败: {e}")
        text = load_material_text(material, limit=2000)
        if text:
            contexts.append(f"资料《{material.name}》摘要：\n{text}")
    return "\n\n".join(contexts)[:limit]


def normalize_suggestion(data, fallback):
    if not isinstance(data, dict):
        return fallback
    analysis = data.get("analysis") or fallback["analysis"]
    questions = data.get("questions") or fallback["questions"]
    normalized_questions = []
    for item in questions[:5]:
        if isinstance(item, dict):
            normalized_questions.append({
                "content": str(item.get("content") or item.get("question") or "请结合刚才的回答继续展开说明。"),
                "purpose": str(item.get("purpose") or "深入了解对方能力和真实情况"),
            })
        else:
            normalized_questions.append({"content": str(item), "purpose": "深入追问"})
    if not normalized_questions:
        normalized_questions = fallback["questions"]
    score = analysis.get("score", fallback["analysis"].get("score", 0)) if isinstance(analysis, dict) else 0
    try:
        score = max(0, min(100, int(float(score))))
    except Exception:
        score = fallback["analysis"].get("score", 0)
    desc = analysis.get("desc") if isinstance(analysis, dict) else None
    return {
        "analysis": {"score": score, "desc": desc or fallback["analysis"]["desc"]},
        "questions": normalized_questions,
        "answers": data.get("answers", []),
    }


def fallback_first_suggestion(scene_name):
    return {
        "analysis": {"score": 0, "desc": f"已进入{scene_name}场景，请先用开放式问题建立上下文。"},
        "questions": [
            {"content": "请先做一下自我介绍，并重点介绍与你当前目标最相关的经历。", "purpose": "快速建立背景画像，判断后续追问方向"},
            {"content": "你能结合一个最有代表性的项目，说明你的职责、关键成果和遇到的难点吗？", "purpose": "验证经历真实性和核心能力"},
            {"content": "这次沟通中你最希望展示或达成的目标是什么？", "purpose": "明确对方诉求，便于后续定向追问"},
        ],
        "answers": [],
    }


def fallback_answer_suggestion(scene_name):
    return {
        "analysis": {"score": 70, "desc": f"回答基本符合{scene_name}场景要求，但还需要通过细节继续验证真实性、深度和匹配度。"},
        "questions": [
            {"content": "你能结合一个具体案例，说明你在其中负责的模块、遇到的难点和解决方案吗？", "purpose": "验证经历真实性和实际解决问题能力"},
            {"content": "如果这个方案遇到高并发、资源受限或异常情况，你会如何进一步优化？", "purpose": "深入考察技术深度、风险意识和系统性思考"},
            {"content": "这件事最终结果如何，有哪些可量化的收益或复盘教训？", "purpose": "判断结果导向和复盘能力"},
        ],
        "answers": [],
    }


def report_to_payload(report, conversation, scene_info, messages=None):
    advantages = parse_json_maybe(report.advantages, []) if report else []
    risks = parse_json_maybe(report.risks, []) if report else []
    follow_up = parse_json_maybe(report.follow_up, []) if report else []
    dimension_scores = parse_json_maybe(report.dimension_scores, {}) if report else {}
    if isinstance(advantages, str):
        advantages = [advantages]
    if isinstance(risks, str):
        risks = [risks]
    if isinstance(follow_up, str):
        follow_up = [{"title": "后续跟进", "desc": follow_up}]
    return {
        "id": report.id if report else None,
        "conversation_id": conversation.id,
        "title": conversation.title,
        "scene_id": conversation.scene_id,
        "scene_name": scene_info["name"],
        "total_score": int(report.total_score if report else 0),
        "dimension_scores": dimension_scores,
        "advantages": advantages,
        "risks": risks,
        "follow_up": follow_up,
        "suggestion": getattr(report, "suggestion", None) or build_final_suggestion(report.total_score if report else 0, scene_info["name"]),
        "duration": calculate_duration(conversation.create_time, conversation.end_time),
        "create_time": serialize_datetime(report.create_time if report else conversation.create_time),
        "interviewer": "系统自动生成",
        "messages": messages or [],
    }


def build_final_suggestion(score, scene_name):
    if score >= 85:
        return f"综合表现优秀，整体高度匹配{scene_name}场景要求，建议优先推进下一步。"
    if score >= 70:
        return f"综合表现良好，基本符合{scene_name}场景要求，建议围绕风险点继续深挖确认。"
    if score >= 60:
        return f"综合表现一般，部分能力仍需验证，建议谨慎推进并安排补充评估。"
    return f"综合表现暂未达到{scene_name}场景的理想要求，建议暂缓推进或重新评估匹配度。"


def generate_report_data(db: Session, conversation: Conversation):
    scene_info = get_scene_info(db, conversation.scene_id)
    messages = db.query(models.ChatMessage).filter(
        models.ChatMessage.conversation_id == conversation.id
    ).order_by(models.ChatMessage.timestamp.asc()).all()
    message_payload = [
        {
            "speaker": msg.speaker,
            "content": msg.content,
            "ai_suggestions": parse_json_maybe(msg.ai_suggestions, {}),
            "timestamp": serialize_datetime(msg.timestamp),
        }
        for msg in messages
    ]
    material_context = get_material_context(db, conversation, limit=4000)
    score_values = []
    for msg in messages:
        suggestion = parse_json_maybe(msg.ai_suggestions, {}) or {}
        analysis = suggestion.get("analysis", {}) if isinstance(suggestion, dict) else {}
        if isinstance(analysis, dict) and analysis.get("score") is not None:
            try:
                score_values.append(float(analysis["score"]))
            except Exception:
                pass
    avg_score = int(sum(score_values) / len(score_values)) if score_values else 70
    dims = (scene_info.get("preset_config") or {}).get("dimensions") or {"communication": 0.35, "logic": 0.35, "technical": 0.3}
    fallback = {
        "total_score": avg_score,
        "dimension_scores": {key: max(50, min(95, avg_score + (idx - 1) * 3)) for idx, key in enumerate(dims.keys())},
        "advantages": ["能够围绕问题进行有效表达", "对话过程中展现出一定的经验基础"],
        "risks": ["部分回答还需要更多具体案例支撑", "关键能力需要继续通过追问验证"],
        "follow_up": [
            {"title": "补充关键案例", "desc": "要求对方补充一个可量化结果的具体项目案例"},
            {"title": "验证薄弱维度", "desc": "围绕评分较低维度安排进一步追问或二次沟通"},
        ],
        "suggestion": build_final_suggestion(avg_score, scene_info["name"]),
    }
    transcript = "\n".join([f"{'对方' if m['speaker'] == 1 else '我'}：{m['content']}" for m in message_payload])
    system_prompt = f"""你是资深{scene_info['name']}评估专家。请根据完整对话、场景要求和参考资料，生成专业、客观、可执行的评估报告。
必须返回严格JSON，不要Markdown，不要额外解释。JSON字段：
{{
  "total_score": 0-100整数,
  "dimension_scores": {{"维度英文key": 0-100整数}},
  "advantages": ["核心优势1", "核心优势2"],
  "risks": ["风险点1", "风险点2"],
  "follow_up": [{{"title": "待跟进标题", "desc": "跟进说明"}}],
  "suggestion": "最终决策建议"
}}
维度必须覆盖这些key：{json.dumps(list(dims.keys()), ensure_ascii=False)}。"""
    messages_for_ai = [{
        "role": "user",
        "content": f"对话标题：{conversation.title}\n场景配置：{json.dumps(scene_info, ensure_ascii=False)}\n参考资料：{material_context}\n完整对话：\n{transcript or '暂无对话内容，请基于已上传资料和场景给出谨慎评估。'}",
    }]
    ai_result = AliBaiLian.chat_completion(messages_for_ai, system_prompt)
    data = parse_ai_json(ai_result, fallback)
    if not isinstance(data, dict):
        data = fallback
    data.setdefault("total_score", fallback["total_score"])
    data.setdefault("dimension_scores", fallback["dimension_scores"])
    data.setdefault("advantages", fallback["advantages"])
    data.setdefault("risks", fallback["risks"])
    data.setdefault("follow_up", fallback["follow_up"])
    data.setdefault("suggestion", fallback["suggestion"])
    try:
        data["total_score"] = max(0, min(100, int(float(data["total_score"]))))
    except Exception:
        data["total_score"] = fallback["total_score"]
    normalized_dims = {}
    for key in dims.keys():
        try:
            normalized_dims[key] = max(0, min(100, int(float((data.get("dimension_scores") or {}).get(key, data["total_score"])))))
        except Exception:
            normalized_dims[key] = data["total_score"]
    data["dimension_scores"] = normalized_dims
    if not isinstance(data.get("advantages"), list):
        data["advantages"] = fallback["advantages"]
    if not isinstance(data.get("risks"), list):
        data["risks"] = fallback["risks"]
    if not isinstance(data.get("follow_up"), list):
        data["follow_up"] = fallback["follow_up"]
    return data, message_payload


def upsert_report(db: Session, conversation: Conversation):
    report_data, message_payload = generate_report_data(db, conversation)
    report = db.query(models.EvaluationReport).filter(
        models.EvaluationReport.conversation_id == conversation.id
    ).first()
    if not report:
        report = models.EvaluationReport(conversation_id=conversation.id, total_score=report_data["total_score"])
        db.add(report)
    report.total_score = report_data["total_score"]
    report.dimension_scores = report_data["dimension_scores"]
    report.advantages = json.dumps(report_data["advantages"], ensure_ascii=False)
    report.risks = json.dumps(report_data["risks"], ensure_ascii=False)
    report.follow_up = json.dumps(report_data["follow_up"], ensure_ascii=False)
    db.commit()
    db.refresh(report)
    payload = report_to_payload(report, conversation, get_scene_info(db, conversation.scene_id), message_payload)
    payload["suggestion"] = report_data["suggestion"]
    return payload


@app.get("/api/scenes")
def get_scenes(db: Session = Depends(get_db)):
    db_scenes = db.query(Scene).order_by(Scene.id.asc()).all()
    if db_scenes:
        return {"code": 200, "data": [scene_to_dict(scene) for scene in db_scenes]}
    return {"code": 200, "data": list(SCENE_FALLBACKS.values())}


@app.post("/api/materials/upload")
async def upload_material(file: UploadFile = File(...), scene_id: int = None, db: Session = Depends(get_db)):
    ext = os.path.splitext(file.filename)[1].lower()
    allowed_ext = [".pdf", ".docx", ".md", ".txt"]
    if ext not in allowed_ext:
        return {"code": 400, "msg": "不支持的文件格式"}
    file_id = str(uuid.uuid4())
    file_path = os.path.join(STORAGE_PATH, "materials", f"{file_id}{ext}")
    with open(file_path, "wb") as buffer:
        buffer.write(await file.read())
    text = FileParser.parse_file(file_path)
    if not text:
        return {"code": 500, "msg": "文件解析失败"}
    chunks = [text[i:i + 1000] for i in range(0, len(text), 1000)]
    vector_store = VectorStore()
    vector_store.add_texts(chunks)
    vector_index_path = os.path.join(STORAGE_PATH, "vectors", f"{file_id}.index")
    vector_store.save_index(vector_index_path)
    material = models.Material(
        name=file.filename,
        file_type=ext[1:],
        file_path=file_path,
        vector_index_path=vector_index_path,
        scene_id=scene_id,
    )
    db.add(material)
    db.commit()
    db.refresh(material)
    return {"code": 200, "data": {"id": material.id, "name": file.filename, "file_type": material.file_type}}


@app.post("/api/conversations/create")
def create_conversation(title: str, scene_id: int, material_ids: str = None, config: str = None, db: Session = Depends(get_db)):
    conversation = models.Conversation(
        title=title,
        scene_id=scene_id,
        material_ids=parse_json_maybe(material_ids, []) or [],
        config=parse_json_maybe(config, {}) or {},
        status=0,
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)
    return {"code": 200, "data": {"id": conversation.id}}


@app.get("/api/conversations")
def list_conversations(keyword: str = "", sceneId: int = None, score: int = None, page: int = 1, pageSize: int = 10, db: Session = Depends(get_db)):
    conversations = db.query(Conversation).order_by(Conversation.create_time.desc()).all()
    rows = []
    for conversation in conversations:
        scene_info = get_scene_info(db, conversation.scene_id)
        report = db.query(models.EvaluationReport).filter(models.EvaluationReport.conversation_id == conversation.id).first()
        row = {
            "id": conversation.id,
            "title": conversation.title,
            "scene_id": conversation.scene_id,
            "scene_name": scene_info["name"],
            "duration": calculate_duration(conversation.create_time, conversation.end_time),
            "total_score": int(report.total_score) if report else None,
            "create_time": serialize_datetime(conversation.create_time),
            "end_time": serialize_datetime(conversation.end_time),
            "status": conversation.status,
        }
        if keyword and keyword.lower() not in row["title"].lower() and keyword.lower() not in row["scene_name"].lower():
            continue
        if sceneId and row["scene_id"] != sceneId:
            continue
        if score is not None and score != "":
            if row["total_score"] is None:
                continue
            if int(score) >= 90 and row["total_score"] < 90:
                continue
            if int(score) == 80 and not (80 <= row["total_score"] < 90):
                continue
            if int(score) == 70 and not (70 <= row["total_score"] < 80):
                continue
            if int(score) == 60 and not (60 <= row["total_score"] < 70):
                continue
            if int(score) == 0 and row["total_score"] >= 60:
                continue
        rows.append(row)
    total = len(rows)
    start = max(0, (page - 1) * pageSize)
    end = start + pageSize
    return {"code": 200, "data": {"list": rows[start:end], "total": total, "page": page, "pageSize": pageSize}}


@app.get("/api/conversations/{conversation_id}")
def get_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    messages = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conversation_id).order_by(models.ChatMessage.timestamp.asc()).all()
    return {"code": 200, "data": {
        "id": conversation.id,
        "title": conversation.title,
        "scene_id": conversation.scene_id,
        "scene": get_scene_info(db, conversation.scene_id),
        "material_ids": parse_json_maybe(conversation.material_ids, []) or [],
        "config": parse_json_maybe(conversation.config, {}) or {},
        "status": conversation.status,
        "audio_path": conversation.audio_path,
        "create_time": serialize_datetime(conversation.create_time),
        "end_time": serialize_datetime(conversation.end_time),
        "messages": [
            {
                "id": msg.id,
                "speaker": msg.speaker,
                "content": msg.content,
                "ai_suggestions": parse_json_maybe(msg.ai_suggestions, {}),
                "timestamp": serialize_datetime(msg.timestamp),
            }
            for msg in messages
        ],
    }}


@app.put("/api/conversations/{conversation_id}/start")
def start_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    if conversation.status == 0 and not conversation.audio_path:
        conversation.create_time = datetime.now()
        conversation.audio_path = "started"
        db.commit()
    return {"code": 200, "data": {"id": conversation.id, "create_time": serialize_datetime(conversation.create_time)}}


@app.put("/api/conversations/{conversation_id}/end")
def end_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    conversation.status = 1
    conversation.end_time = datetime.now()
    db.commit()
    report = upsert_report(db, conversation)
    return {"code": 200, "data": report}


@app.delete("/api/conversations/{conversation_id}")
def delete_conversation(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conversation_id).delete()
    db.query(models.EvaluationReport).filter(models.EvaluationReport.conversation_id == conversation_id).delete()
    db.delete(conversation)
    db.commit()
    return {"code": 200, "msg": "删除成功"}


@app.post("/api/audio/transcribe")
def transcribe_audio(audio: UploadFile = File(...), conversation_id: int = Form(None), db: Session = Depends(get_db)):
    suffix = os.path.splitext(audio.filename or "record.wav")[1] or ".wav"
    audio_dir = os.path.join(STORAGE_PATH, "audios", str(conversation_id or "temp"))
    os.makedirs(audio_dir, exist_ok=True)
    audio_path = os.path.join(audio_dir, f"{uuid.uuid4()}{suffix}")
    try:
        with open(audio_path, "wb") as buffer:
            buffer.write(audio.file.read())
        if conversation_id:
            conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
            if conversation:
                conversation.audio_path = audio_dir
                db.commit()

        asr_path, audio_info = prepare_audio_for_asr(audio_path)
        if audio_info.get("silent"):
            print(f"转写跳过静音: file={audio_path}, info={audio_info}")
            return {"code": 200, "data": {"text": "", "speaker": 1, "audio_path": audio_path, "audio_info": audio_info}}

        class EmptyCallback(RecognitionCallback):
            pass

        audio_format = os.path.splitext(asr_path)[1].replace(".", "").lower() or "wav"
        recognition = Recognition(
            model="paraformer-realtime-v2",
            callback=EmptyCallback(),
            format=audio_format,
            sample_rate=16000,
            language_hints=["zh", "en"],
            disfluency_removal_enabled=False,
            diarization_enabled=True,
            speaker_count=2,
        )
        response = recognition.call(asr_path)
        if response.status_code == 200:
            sentences = response.get_sentence() or []
            if isinstance(sentences, dict):
                sentences = [sentences]
            text_parts = []
            speaker = 1
            for sentence in sentences:
                if not isinstance(sentence, dict):
                    continue
                text = sentence.get("text") or sentence.get("sentence") or ""
                if text:
                    text_parts.append(text)
                if sentence.get("speaker_id") is not None:
                    try:
                        speaker = int(sentence.get("speaker_id")) + 1
                    except Exception:
                        speaker = 1
            output = getattr(response, "output", {}) or {}
            if not text_parts and isinstance(output.get("sentence"), dict):
                text_parts.append(output["sentence"].get("text", ""))
            text = "".join(text_parts).strip()
            print(f"转写成功: file={audio_path}, asr_file={asr_path}, info={audio_info}, text={text[:80]}")
            return {"code": 200, "data": {"text": text, "speaker": speaker, "audio_path": audio_path, "audio_info": audio_info}}
        print(f"转写失败: status={response.status_code}, code={getattr(response, 'code', '')}, message={getattr(response, 'message', '')}")
        return {"code": 500, "msg": f"语音转写失败: {getattr(response, 'message', '')}"}
    except Exception as e:
        print(f"转写错误: {e}")
        return {"code": 500, "msg": str(e)}


def resolve_realtime_speaker(sentence: dict, current_speaker: int, speaker_map: dict):
    speaker_key = None
    if isinstance(sentence, dict):
        if sentence.get("speaker_id") is not None:
            speaker_key = sentence.get("speaker_id")
        elif sentence.get("speaker") is not None:
            speaker_key = sentence.get("speaker")
    if speaker_key is None:
        return current_speaker, False
    if speaker_key not in speaker_map:
        if len(speaker_map) == 0:
            speaker_map[speaker_key] = current_speaker if current_speaker in (0, 1) else 0
        else:
            used = set(speaker_map.values())
            speaker_map[speaker_key] = 0 if 1 in used and 0 not in used else 1
    return speaker_map[speaker_key], True


@app.websocket("/ws/{conversation_id}")
async def websocket_endpoint(websocket: WebSocket, conversation_id: int, db: Session = Depends(get_db)):
    await websocket.accept()
    conversation = db.query(models.Conversation).filter(models.Conversation.id == conversation_id).first()
    if not conversation:
        await websocket.send_json({"type": "error", "msg": "对话不存在"})
        await websocket.close()
        return

    scene_info = get_scene_info(db, conversation.scene_id)
    result_queue = queue.Queue()
    callback = RealtimeASRCallback(result_queue)
    recognition = Recognition(
        model="paraformer-realtime-v2",
        callback=callback,
        format="pcm",
        sample_rate=16000,
        language_hints=["zh", "en"],
        disfluency_removal_enabled=False,
        diarization_enabled=True,
        speaker_count=2,
    )
    stop_event = threading.Event()
    speaker_map = {}
    current_speaker = 0
    final_texts = set()
    analysis_queue = asyncio.Queue()
    send_lock = asyncio.Lock()

    async def safe_send(message: dict):
        async with send_lock:
            await websocket.send_json(message)

    async def analyze_opponent_text(text: str, speaker_for_text: int):
        related_context = get_material_context(db, conversation, text, limit=3000)
        fallback = fallback_answer_suggestion(scene_info["name"])
        system_prompt = f"""你是专业的{scene_info['name']}实时辅助AI，像一位正在旁听的面试官/谈判顾问。
只分析“对方”的发言，实时输出对回答质量的判断、风险点和下一步追问建议。
必须返回严格JSON，包含analysis、questions、answers，不要Markdown。"""
        messages = [{"role": "user", "content": f"参考资料：{related_context}\n对方当前发言：{text}\n请评价这段回答并生成3个具体深挖追问。"}]
        await safe_send({"type": "suggestion_start", "content": text, "speaker": speaker_for_text})

        stream_queue = queue.Queue()

        def produce_stream():
            try:
                for chunk in AliBaiLian.chat_completion_stream(messages, system_prompt):
                    stream_queue.put(chunk)
                stream_queue.put({"done": True})
            except Exception as e:
                stream_queue.put({"error": str(e)})

        threading.Thread(target=produce_stream, daemon=True).start()
        full_text = ""
        error_message = None
        while True:
            chunk = await asyncio.to_thread(stream_queue.get)
            if chunk.get("done"):
                break
            if chunk.get("error"):
                error_message = chunk.get("error")
                break
            delta = chunk.get("delta") or ""
            full_text = chunk.get("full_text") or (full_text + delta)
            if delta:
                await safe_send({"type": "suggestion_delta", "delta": delta, "full_text": full_text, "speaker": speaker_for_text})

        if error_message:
            print(f"实时AI流式分析失败: {error_message}")
            suggestions = fallback
            await safe_send({"type": "suggestion_error", "msg": "AI流式分析失败，已使用默认建议", "speaker": speaker_for_text})
        else:
            suggestions = normalize_suggestion(parse_ai_json(full_text, fallback), fallback)

        msg = models.ChatMessage(conversation_id=conversation_id, speaker=speaker_for_text, content=text, ai_suggestions=suggestions)
        db.add(msg)
        db.commit()
        await safe_send({"type": "suggestion", "content": text, "speaker": speaker_for_text, "suggestions": suggestions})

    async def analysis_worker():
        try:
            while not stop_event.is_set():
                item = await analysis_queue.get()
                if item is None:
                    break
                await analyze_opponent_text(item["text"], item["speaker"])
        except Exception as e:
            print(f"实时AI分析队列错误: {e}")
            try:
                await safe_send({"type": "suggestion_error", "msg": str(e)})
            except Exception:
                pass

    async def pump_results():
        try:
            while not stop_event.is_set():
                try:
                    event = await asyncio.to_thread(result_queue.get, True, 0.2)
                except queue.Empty:
                    continue
                speaker_detected = False
                if event.get("type") == "asr_result":
                    sentence = event.get("sentence") or {}
                    auto_speaker, speaker_detected = resolve_realtime_speaker(sentence, current_speaker, speaker_map)
                    event["speaker"] = auto_speaker
                    event["speaker_detected"] = speaker_detected
                else:
                    event["speaker"] = current_speaker
                await safe_send(event)
                if event.get("type") == "asr_result" and event.get("is_final"):
                    text = (event.get("text") or "").strip()
                    speaker_for_text = event.get("speaker", current_speaker)
                    final_key = (speaker_for_text, text)
                    if text and final_key not in final_texts:
                        final_texts.add(final_key)
                        if speaker_for_text == 1:
                            await analysis_queue.put({"text": text, "speaker": speaker_for_text})
                        else:
                            msg = models.ChatMessage(conversation_id=conversation_id, speaker=speaker_for_text, content=text, ai_suggestions={})
                            db.add(msg)
                            db.commit()
        except Exception as e:
            print(f"实时识别结果发送错误: {e}")

    pump_task = asyncio.create_task(pump_results())
    analysis_task = asyncio.create_task(analysis_worker())
    try:
        recognition.start()
        await safe_send({"type": "asr_status", "status": "started"})
        while True:
            message = await websocket.receive()
            if "bytes" in message and message["bytes"]:
                recognition.send_audio_frame(message["bytes"])
            elif "text" in message and message["text"]:
                data = parse_json_maybe(message["text"], {}) or {}
                if data.get("type") == "speaker":
                    current_speaker = int(data.get("speaker", 1))
                    await safe_send({"type": "speaker", "speaker": current_speaker})
                elif data.get("type") == "stop":
                    break
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"实时ASR WebSocket错误: {e}")
        try:
            await safe_send({"type": "error", "msg": str(e)})
        except Exception:
            pass
    finally:
        stop_event.set()
        try:
            recognition.stop()
        except Exception:
            pass
        try:
            await analysis_queue.put(None)
        except Exception:
            pass
        pump_task.cancel()
        analysis_task.cancel()


@app.get("/api/ai/first-suggestion")
def get_first_suggestion(conversationId: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversationId).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    scene_info = get_scene_info(db, conversation.scene_id)
    material_context = get_material_context(db, conversation, limit=5000)
    fallback = fallback_first_suggestion(scene_info["name"])
    system_prompt = f"""你是专业的{scene_info['name']}主持/面试辅助AI。请基于场景和上传资料，为用户生成开场后的首轮专业提问建议。
要求：
1. 问题必须贴合上传资料，不要泛泛而谈；
2. 优先验证关键经历、能力、风险点或合作需求；
3. 返回严格JSON：{{"analysis":{{"score":0,"desc":"进入对话，说明提问策略"}},"questions":[{{"content":"问题","purpose":"目的"}}],"answers":[]}}。"""
    messages = [{"role": "user", "content": f"场景：{json.dumps(scene_info, ensure_ascii=False)}\n上传资料：{material_context or '暂无上传资料'}\n请生成3个首轮问题建议。"}]
    ai_result = AliBaiLian.chat_completion(messages, system_prompt)
    data = normalize_suggestion(parse_ai_json(ai_result, fallback), fallback)
    return {"code": 200, "data": data}


@app.post("/api/ai/analyze")
def analyze_answer(data: dict, db: Session = Depends(get_db)):
    content = (data.get("content") or "").strip()
    context = data.get("context", [])
    conversation_id = data.get("conversationId")
    speaker = int(data.get("speaker", 1))
    if not content:
        return {"code": 400, "msg": "内容不能为空"}
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    scene_info = get_scene_info(db, conversation.scene_id)
    material_context = get_material_context(db, conversation, content, limit=5000)
    db_messages = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conversation.id).order_by(models.ChatMessage.timestamp.desc()).limit(10).all()
    history = list(reversed([
        {"speaker": msg.speaker, "content": msg.content, "ai_suggestions": parse_json_maybe(msg.ai_suggestions, {})}
        for msg in db_messages
    ]))
    if context:
        history.extend(context[-5:])
    fallback = fallback_answer_suggestion(scene_info["name"])
    system_prompt = f"""你是专业的{scene_info['name']}实时辅助AI，目标是代替用户思考下一步对话策略。
请根据对方当前回答、历史上下文、上传资料和场景配置，输出专业评价和下一步深挖问题。
必须返回严格JSON：
{{
  "analysis": {{"score": 0-100整数, "desc": "评价回答质量、匹配度、疑点和可追问点"}},
  "questions": [{{"content": "下一步提问", "purpose": "提问目的"}}],
  "answers": [{{"content": "如果用户需要回应，可使用的话术", "style": "正式/简洁/追问"}}]
}}
问题要具体、贴合资料、能逼近真实能力，不要泛泛提问。"""
    messages = [{
        "role": "user",
        "content": f"场景：{json.dumps(scene_info, ensure_ascii=False)}\n参考资料：{material_context}\n历史上下文：{json.dumps(history, ensure_ascii=False)}\n对方当前回答：{content}\n请评价并生成3个下一步深挖问题。",
    }]
    ai_result = AliBaiLian.chat_completion(messages, system_prompt)
    suggestions = normalize_suggestion(parse_ai_json(ai_result, fallback), fallback)
    msg = models.ChatMessage(
        conversation_id=conversation.id,
        speaker=speaker,
        content=content,
        ai_suggestions=suggestions,
    )
    db.add(msg)
    db.commit()
    return {"code": 200, "data": suggestions}


@app.post("/api/reports/{conversation_id}/generate")
def generate_report(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    if conversation.status != 1:
        conversation.status = 1
        conversation.end_time = datetime.now()
        db.commit()
    return {"code": 200, "data": upsert_report(db, conversation)}


@app.get("/api/reports/{conversation_id}")
def get_report(conversation_id: int, db: Session = Depends(get_db)):
    conversation = db.query(Conversation).filter(Conversation.id == conversation_id).first()
    if not conversation:
        return {"code": 404, "msg": "对话不存在"}
    report = db.query(models.EvaluationReport).filter(models.EvaluationReport.conversation_id == conversation_id).first()
    if not report:
        return {"code": 404, "msg": "报告不存在"}
    messages = db.query(models.ChatMessage).filter(models.ChatMessage.conversation_id == conversation_id).order_by(models.ChatMessage.timestamp.asc()).all()
    message_payload = [
        {"id": msg.id, "speaker": msg.speaker, "content": msg.content, "ai_suggestions": parse_json_maybe(msg.ai_suggestions, {}), "timestamp": serialize_datetime(msg.timestamp)}
        for msg in messages
    ]
    return {"code": 200, "data": report_to_payload(report, conversation, get_scene_info(db, conversation.scene_id), message_payload)}


@app.get("/api/configs")
def get_configs(db: Session = Depends(get_db)):
    configs = db.query(models.SystemConfig).all()
    data = {item.config_key: item.config_value for item in configs}
    data.setdefault("model_version", "qwen-max")
    data.setdefault("storage_path", STORAGE_PATH)
    data.setdefault("ali_api_key", os.getenv("ALI_API_KEY", ""))
    return {"code": 200, "data": data}


@app.post("/api/configs/test")
def test_configs():
    try:
        result = AliBaiLian.chat_completion([{"role": "user", "content": "请回复：连接正常"}], "你是连接测试助手。")
        return {"code": 200, "data": {"ok": bool(result), "message": result or "连接可用但模型未返回内容"}}
    except Exception as e:
        return {"code": 500, "msg": str(e)}


if __name__ == "__main__":
    import uvicorn
    port = int(os.getenv("PORT", 8000))
    uvicorn.run(app, host=os.getenv("HOST", "0.0.0.0"), port=port)
