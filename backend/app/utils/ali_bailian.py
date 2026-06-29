import dashscope
from dashscope.audio.asr import Transcription
from dashscope import TextEmbedding
from dashscope import Generation
import json
from dotenv import load_dotenv
import os

load_dotenv()
dashscope.api_key = os.getenv("ALI_API_KEY", "sk-2702af01d3f648e69e948f7f8fb68822")

class AliBaiLian:
    CHAT_MODEL = os.getenv("ALI_CHAT_MODEL", "qwen-max")

    @staticmethod
    def _extract_generation_content(resp):
        output = getattr(resp, 'output', None)
        if not output:
            return ""
        choices = output.get('choices') if isinstance(output, dict) else getattr(output, 'choices', None)
        if choices:
            first = choices[0]
            message = first.get('message') if isinstance(first, dict) else getattr(first, 'message', None)
            if isinstance(message, dict):
                return message.get('content') or ""
            if message is not None:
                return getattr(message, 'content', None) or ""
        return output.get('text') if isinstance(output, dict) else (getattr(output, 'text', None) or "")

    @staticmethod
    def audio_transcribe(audio_file_path: str):
        """语音文件转写"""
        try:
            transcribe = Transcription(
                file_path=audio_file_path,
                format='pcm',
                sample_rate=16000,
                language='zh',
                enable_speaker_diarization=True,
                speaker_count=2
            )
            result = transcribe.start()
            if result.status_code == 200:
                return result.output
            return None
        except Exception as e:
            print(f"语音转写错误: {e}")
            return None

    @staticmethod
    def get_embedding(text: str):
        """获取文本向量"""
        try:
            resp = TextEmbedding.call(
                model=TextEmbedding.Models.text_embedding_v1,
                input=text
            )
            if resp.status_code == 200:
                return resp.output["embeddings"][0]["embedding"]
            return None
        except Exception as e:
            print(f"向量生成错误: {e}")
            return None

    @staticmethod
    def chat_completion(messages: list, system_prompt: str = None):
        """大模型对话"""
        try:
            request_messages = list(messages)
            if system_prompt:
                request_messages.insert(0, {"role": "system", "content": system_prompt})
            resp = Generation.call(
                model=AliBaiLian.CHAT_MODEL,
                messages=request_messages,
                result_format='message',
                temperature=0.7,
                max_tokens=1500
            )
            if resp.status_code != 200:
                print(f"大模型调用失败: model={AliBaiLian.CHAT_MODEL}, status={resp.status_code}, code={getattr(resp, 'code', '')}, message={getattr(resp, 'message', '')}")
                return None
            content = AliBaiLian._extract_generation_content(resp)
            return content or None
        except Exception as e:
            print(f"大模型调用错误: {e}")
            return None

    @staticmethod
    def chat_completion_stream(messages: list, system_prompt: str = None):
        """流式大模型对话，逐段产出新增文本。"""
        request_messages = list(messages)
        if system_prompt:
            request_messages.insert(0, {"role": "system", "content": system_prompt})
        responses = Generation.call(
            model=AliBaiLian.CHAT_MODEL,
            messages=request_messages,
            result_format='message',
            temperature=0.7,
            max_tokens=1500,
            stream=True,
            incremental_output=True,
        )
        full_text = ""
        for resp in responses:
            if getattr(resp, 'status_code', 200) != 200:
                print(f"大模型流式调用失败: model={AliBaiLian.CHAT_MODEL}, status={getattr(resp, 'status_code', '')}, code={getattr(resp, 'code', '')}, message={getattr(resp, 'message', '')}")
                continue
            content = AliBaiLian._extract_generation_content(resp)
            if not content:
                continue
            if content.startswith(full_text):
                delta = content[len(full_text):]
                full_text = content
            else:
                delta = content
                full_text += content
            if delta:
                yield {"delta": delta, "full_text": full_text}
