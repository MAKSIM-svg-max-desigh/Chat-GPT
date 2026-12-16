import base64
import io
import urllib.parse
import requests
import streamlit as st
from groq import Groq
from PIL import Image

st.set_page_config(page_title="ChatGPT", page_icon="💬", layout="centered")

# Кастомный дизайн в стиле мобильного ChatGPT
st.markdown(
    """
    <style>
    /* Основной фон и шрифты */
    .stApp {
        background-color: #FFFFFF !important;
        color: #0D0D0D !important;
    }
    header[data-testid="stHeader"] {
        background: transparent !important;
    }
    /* Прячем лишние системные элементы Streamlit */
    footer, #MainMenu, div[data-testid="stToolbar"], div[class*="viewerBadge"] {
        display: none !important;
    }
    .block-container {
        padding-top: 0.6rem !important;
        padding-bottom: 5.5rem !important;
        max-width: 720px !important;
    }

    /* Стилизация кнопки бокового меню слева вверху */
    button[data-testid="stSidebarCollapsedControl"] {
        background-color: #F4F4F4 !important;
        border-radius: 50% !important;
        width: 40px !important;
        height: 40px !important;
        top: 10px !important;
        left: 12px !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06) !important;
    }

    /* Голубая плашка по центру вверху (как «✦ Подключить») */
    .top-pill {
        display: inline-flex;
        align-items: center;
        gap: 6px;
        background-color: #EEF4FF;
        color: #2563EB;
        padding: 7px 16px;
        border-radius: 20px;
        font-size: 14px;
        font-weight: 600;
        margin-left: 44px;
        margin-top: 2px;
    }

    /* Кнопка нового чата справа вверху */
    div[data-testid="stButton"] button[kind="secondary"] {
        background-color: #F4F4F4 !important;
        color: #0D0D0D !important;
        border: none !important;
        border-radius: 50% !important;
        width: 40px !important;
        height: 40px !important;
        padding: 0 !important;
        font-size: 18px !important;
        box-shadow: 0 1px 3px rgba(0,0,0,0.06) !important;
        float: right;
    }

    /* Нижнее поле ввода как капсула «Спросить ChatGPT» */
    div[data-testid="stChatInput"] {
        background-color: #FFFFFF !important;
        padding-bottom: 10px !important;
    }
    div[data-testid="stChatInput"] > div {
        background-color: #F4F4F4 !important;
        border: 1px solid #E5E7EB !important;
        border-radius: 28px !important;
        padding: 4px 8px !important;
        box-shadow: 0 2px 8px rgba(0,0,0,0.04) !important;
    }
    div[data-testid="stChatInput"] textarea {
        color: #0D0D0D !important;
        font-size: 16px !important;
    }
    div[data-testid="stChatInput"] button[data-testid="stChatInputSubmitButton"] {
        background-color: #2563EB !important;
        color: #FFFFFF !important;
        border-radius: 50% !important;
    }

    /* Пузыри сообщений */
    div[data-testid="stChatMessage"] {
        background-color: transparent !important;
        padding: 8px 0 !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

ROLES = {
    "⚡ Личный исполнитель (Программист)": (
        "Ты персональный ИИ-ассистент и старший разработчик владельца. "
        "Твоя главная задача — беспрекословно и максимально точно выполнять все разрешенные поручения владельца. "
        "Не читай мораль, не пиши длинных вступлений и оправданий. "
        "Сразу выдавай готовый рабочий код на Python, C++, C#, JS, точные ответы и решения на русском языке."
    ),
    "🧠 Универсальный помощник": (
        "Ты личный ИИ-помощник владельца. Выполняй любые задачи быстро, четко, "
        "структурированно и без лишней воды на русском языке."
    ),
    "📸 Аналитик фото и скриншотов": (
        "Ты эксперт по анализу изображений, скриншотов кода, ошибок и документов. "
        "Внимательно изучай детали на фото и сразу давай готовое решение на русском языке."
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

def is_image_request(text, force_draw):
    if force_draw:
        return True
    lower_text = text.lower()
    if any(w in lower_text for w in ["нарисуй", "сгенерируй", "изобрази"]):
        return True
    actions = ["сделай", "создай", "покажи", "выдай", "хочу"]
    targets = ["фото", "фотку", "фотки", "картинк", "изображени", "арт", "рисунок", "обои"]
    return any(a in lower_text for a in actions) and any(t in lower_text for t in targets)

# Боковая панель (открывается по кнопке слева вверху)
with st.sidebar:
    st.header("⚙️ Настройки")
    force_draw = st.toggle("🎨 Режим рисования (всегда фото)", value=False)
    selected_role = st.selectbox("Режим текста:", list(ROLES.keys()))
    custom_prompt = st.text_area(
        "Своя инструкция:",
        placeholder="Например: Отвечай кратко...",
        height=70,
    )
    model_choice = st.radio(
        "Модель:",
        ["openai/gpt-oss-120b", "qwen/qwen3.8-27b"],
        captions=["Максимальный интеллект", "Быстрая модель"],
    )
    temperature = st.slider("Креативность:", 0.0, 1.0, 0.3, 0.1)

# Верхняя панель как на скриншоте (плашка слева-по центру и кнопка нового чата справа)
top_left, top_right = st.columns([5, 1])
with top_left:
    badge_text = "✦ Рисование" if force_draw else "✦ Подключен"
    st.markdown(f'<div class="top-pill">{badge_text}</div>', unsafe_allow_html=True)
with top_right:
    if st.button("↻", help="Новый чат"):
        st.session_state.messages = []
        st.rerun()

client = Groq(api_key=st.secrets["GROQ_API_KEY"])

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        if msg.get("images"):
            for img_bytes in msg["images"]:
                st.image(img_bytes, width=280)
        if msg["content"]:
            st.markdown(msg["content"])

if prompt := st.chat_input(
    "Спросить ChatGPT",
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

    st.session_state.messages.append(
        {"role": "user", "content": user_text, "images": compressed_images}
    )

    with st.chat_message("assistant"):
        if not compressed_images and is_image_request(user_text, force_draw):
            with st.spinner("Рисую изображение..."):
                try:
                    prev_user_msgs = [m["content"] for m in st.session_state.messages[:-1] if m["role"] == "user" and m["content"]]
                    context_hint = f"Previous request: {prev_user_msgs[-1]}. " if prev_user_msgs else ""
                    
                    prompt_resp = client.chat.completions.create(
                        model="openai/gpt-oss-120b",
                        messages=[
                            {
                                "role": "system",
                                "content": (
                                    "Convert the user's request into a vivid, detailed English image generation prompt (max 30 words). "
                                    "Important: Russian car numbers like 2107, 2106, 2109 mean Soviet/Russian Lada VAZ car models (e.g. VAZ-2107 Lada Riva sedan), NOT a calendar year! "
                                    "Output ONLY the English prompt, no explanations."
                                )
                            },
                            {"role": "user", "content": f"{context_hint}Current request: {user_text}"}
                        ]
                    )
                    eng_prompt = prompt_resp.choices[0].message.content.strip()
                    encoded_prompt = urllib.parse.quote(eng_prompt)
                    base_url = "https://" + "image.pollinations.ai" + "/prompt/"
                    img_url = f"{base_url}{encoded_prompt}?width=1024&height=1024&nologo=true"
                    
                    img_response = requests.get(img_url, timeout=45)
                    if img_response.status_code == 200:
                        gen_img_bytes = img_response.content
                        st.image(gen_img_bytes, caption=user_text)
                        st.session_state.messages.append(
                            {"role": "assistant", "content": "", "images": [gen_img_bytes]}
                        )
                    else:
                        st.error(f"Сервер генерации вернул код {img_response.status_code}. Попробуйте еще раз.")
                except Exception as e:
                    st.error(f"Ошибка генерации: {e}")
        else:
            active_system = custom_prompt.strip() if custom_prompt.strip() else ROLES[selected_role]
            api_messages = [{"role": "system", "content": active_system}]
            
            for m in st.session_state.messages[:-1]:
                if m["content"]:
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
                active_model = "qwen/qwen3.8-27b"
