import streamlit as st
from groq import Groq

st.set_page_config(page_title="Мой ИИ", page_icon="🤖")
st.title("🤖 Мой личный ChatGPT")

# Подключаем ключ из безопасного хранилища сервера
client = Groq(api_key=st.secrets["GROQ_API_KEY"])

# Инициализируем историю переписки (память диалога)
if "messages" not in st.session_state:
    st.session_state.messages = [
        {"role": "system", "content": "Ты полезный ИИ-ассистент. Отвечай понятно и по делу на русском языке."}
    ]

# Отображаем старые сообщения на экране
for msg in st.session_state.messages:
    if msg["role"] != "system":
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

# Поле ввода сообщения внизу экрана (как в ChatGPT)
if prompt := st.chat_input("Напишите сообщение..."):
    # Показываем сообщение пользователя
    st.session_state.messages.append({"role": "user", "content": prompt})
    with st.chat_message("user"):
        st.markdown(prompt)

    # Получаем и показываем ответ нейросети
    with st.chat_message("assistant"):
        try:
            response = client.chat.completions.create(
                model="llama-3.3-70b-versatile",
                messages=st.session_state.messages
            )
            reply = response.choices[0].message.content
            st.markdown(reply)
            st.session_state.messages.append({"role": "assistant", "content": reply})
        except Exception as e:
            st.error(f"Ошибка: {e}")
