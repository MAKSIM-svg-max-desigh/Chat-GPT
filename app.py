import base64
import io
import streamlit as st
from groq import Groq
from PIL import Image

st.set_page_config(page_title="Мой ИИ", page_icon="⚡", layout="centered")

# Скрываем шапку сайта, меню Streamlit и кнопку Manage app внизу
st.markdown(
    """
    <style>
    header[data-testid="stHeader"] {display: none !important;}
    footer {display: none !important;}
    #MainMenu {visibility: hidden !important;}
    div[data-testid="stToolbar"] {display: none !important;}
    div[class*="viewerBadge"] {display: none !important;}
    .block-container {padding-top: 1.2rem !important;}
    </style>
    """,
    unsafe_allow_html=True,
)

st.title("⚡ Мой ИИ")

ROLES = {
    "💻 Старший программист": (
        "Ты личный ИИ-ассистент и старший инженер-программист с глубокими знаниями "
        "в Python, C++, C#, JavaScript, архитектуре ПО и разработке приложений. "
        "Пиши чистый рабочий код с пояснениями и отвечаешь максимально по делу на русском языке."
    ),
    "🧠 Универсальный ассистент": (
        "Ты мощный персональный ИИ-помощник владельца. Отвечай структурированно, "
        "глубоко, понятно и по делу на русском языке."
    ),
    "📸 Аналитик фото и скриншотов": (
        "Ты эксперт по анализу изображений, скриншотов кода, ошибок и документов. "
        "Внимательно изучай детали на фото и давай точные решения на русском языке."
    ),
}

def compress_image(image_bytes):
    img = Image.open(io.BytesIO(image_bytes))
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")
    img.thumbnail((1024, 1024))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=80)
    return buf.getvalue()

with st.sidebar:
    st.header("⚙️ Настройки")
    selected_role = st.selectbox("Режим работы:", list(ROLES.keys()))
    custom_prompt = st.text_area(
        "Своя инструкция:",
        placeholder="Например: Отвечай кратко...",
        height=80,
    )
    model_choice = st.radio(
        "Модель:",
        ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        captions=["Максимальный интеллект", "Быстрая модель"],
    )
    temperature = st.slider("Креативность:", 0.0, 1.0, 0.3, 0.1)
    st.divider()
    if st.button("🗑️ Новый чат", use_container_width=True):
        st.session_state.messages = []
        st.rerun()

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("images"):
            for img_bytes in msg["images"]:
                st.image(img_bytes, width=250)
        if msg["content"]:
            st.markdown(msg["content"])

if prompt := st.chat_input(
    "Напишите сообщение...",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp"],
):
    user_text = prompt.text or ""
    files = prompt.files or []
    compressed_images = [compress_image(f.getvalue()) for f in files]

    with st.chat_message("user"):
        for img_b in compressed_images:
            st.image(img_b, width=250)
        if user_text:
            st.markdown(user_text)

    active_system = custom_prompt.strip() if custom_prompt.strip() else ROLES[selected_role]
    api_messages = [{"role": "system", "content": active_system}]
    
    for m in st.session_state.messages:
        api_messages.append({"role": m["role"], "content": m["content"]})

    if compressed_images:
        content_parts = [
            {"type": "text", "text": user_text or "Подробно разбери, что изображено на фото."}
        ]
        for img_b in compressed_images:
            b64 = base64.b64encode(img_b).decode("utf-8")
            content_parts.append(
                {"type": "image_url", "image_url": {"url": f"data:image/jpeg;base64,{b64}"}}
            )
        api_messages.append({"role": "user", "content": content_parts})
        active_model = "meta-llama/llama-4-scout-17b-16e-instruct"
    else:
        api_messages.append({"role": "user", "content": user_text})
        active_model = model_choice

    st.session_state.messages.append(
        {"role": "user", "content": user_text, "images": compressed_images}
    )

    with st.chat_message("assistant"):
        try:
            stream = client.chat.completions.create(
                model=active_model,
                messages=api_messages,
                temperature=temperature,
                stream=True,
            )
            def stream_generator():
                for chunk in stream:
                    delta = chunk.choices[0].delta.content
                    if delta:
                        yield delta

            reply = st.write_stream(stream_generator())
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            st.error(f"Ошибка: {e}")
