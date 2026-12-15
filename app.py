import base64
import streamlit as st
from groq import Groq

st.set_page_config(page_title="Мой ИИ Pro", page_icon="⚡", layout="centered")
st.title("⚡ Мой личный ChatGPT Pro")

# Словарь готовых ролей
ROLES = {
    "💻 Старший программист": (
        "Ты личный ИИ-ассистент и старший инженер-программист с глубокими знаниями "
        "в Python, C++, C#, JavaScript, архитектуре ПО, базах данных и разработке приложений. "
        "Ты четко выполняешь задачи владельца, пишешь чистый рабочий код с пояснениями "
        "и отвечаешь максимально по делу на русском языке."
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

# Боковая панель управления
with st.sidebar:
    st.header("⚙️ Панель управления")
    
    selected_role = st.selectbox("Режим работы ИИ:", list(ROLES.keys()))
    custom_prompt = st.text_area(
        "Своя инструкция (необязательно):",
        placeholder="Например: Отвечай очень кратко или пиши код только на Python...",
        height=80,
    )
    
    model_choice = st.radio(
        "Модель для текста:",
        ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        captions=["Максимальный интеллект (рекомендуется)", "Быстрая универсальная модель"],
    )
    
    temperature = st.slider(
        "Креативность (0 = точный код, 1 = фантазия):",
        min_value=0.0,
        max_value=1.0,
        value=0.3,
        step=0.1,
    )
    
    st.divider()
    col1, col2 = st.columns(2)
    with col1:
        if st.button("🗑️ Очистить", use_container_width=True):
            st.session_state.messages = []
            st.rerun()
    with col2:
        if st.session_state.get("messages"):
            chat_text = "\n\n".join(
                [f"{'Вы' if m['role'] == 'user' else 'ИИ'}: {m['content']}" for m in st.session_state.messages]
            )
            st.download_button(
                "💾 Скачать",
                data=chat_text,
                file_name="chat_history.txt",
                mime="text/plain",
                use_container_width=True,
            )

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

if "messages" not in st.session_state:
    st.session_state.messages = []

# Вывод истории сообщений
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("images"):
            for img_bytes in msg["images"]:
                st.image(img_bytes, width=260)
        if msg["content"]:
            st.markdown(msg["content"])

# Поле ввода с прикреплением файлов
if prompt := st.chat_input(
    "Задайте вопрос, попросите код или прикрепите фото...",
    accept_file=True,
    file_type=["png", "jpg", "jpeg", "webp"],
):
    user_text = prompt.text or ""
    files = prompt.files or []
    images_bytes = [f.getvalue() for f in files]

    with st.chat_message("user"):
        for img_b in images_bytes:
            st.image(img_b, width=260)
        if user_text:
            st.markdown(user_text)

    # Итоговый системный промпт
    active_system = custom_prompt.strip() if custom_prompt.strip() else ROLES[selected_role]
    api_messages = [{"role": "system", "content": active_system}]
    
    for m in st.session_state.messages:
        api_messages.append({"role": m["role"], "content": m["content"]})

    # Подготовка запроса (с фото или только текст)
    if files:
        content_parts = [
            {"type": "text", "text": user_text or "Подробно разбери, что изображено на фото."}
        ]
        for f, img_b in zip(files, images_bytes):
            b64 = base64.b64encode(img_b).decode("utf-8")
            mime = f.type or "image/jpeg"
            content_parts.append(
                {"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}}
            )
        api_messages.append({"role": "user", "content": content_parts})
        active_model = "qwen/qwen3.8-27b"
    else:
        api_messages.append({"role": "user", "content": user_text})
        active_model = model_choice

    st.session_state.messages.append(
        {"role": "user", "content": user_text, "images": images_bytes}
    )

    # Генерация ответа с плавной печатью (streaming)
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

