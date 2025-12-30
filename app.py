import streamlit as st
import streamlit.components.v1 as components
import asyncio
import edge_tts
from pydub import AudioSegment
import io
import os
import re
import uuid
import hashlib
import time

# ================= 页面基础配置 =================
st.set_page_config(page_title="听写助手", layout="centered")

# ================= 自定义样式 =================
st.markdown("""
<style>
    /* 放大音频播放器 */
    audio {
        width: 100% !important;
        height: 60px !important;
        min-height: 60px !important;
    }

    /* 调整音频控件的整体容器 */
    [data-testid="stAudio"] {
        width: 100% !important;
    }

    /* 放大音频播放器的控制按钮 */
    audio::-webkit-media-controls-panel {
        height: 60px !important;
    }

    audio::-webkit-media-controls-play-button {
        width: 40px !important;
        height: 40px !important;
        transform: scale(3.0);
    }

    audio::-webkit-media-controls-current-time-display,
    audio::-webkit-media-controls-time-remaining-display {
        font-size: 14px !important;
    }

    /* Firefox 浏览器支持 */
    audio::-moz-media-controls {
        height: 60px !important;
    }
</style>
""", unsafe_allow_html=True)

# ================= localStorage 持久化脚本 =================
def generate_auth_token():
    """生成安全的认证 token"""
    SECRET_PASSWORD = os.getenv("APP_PASSWORD", "123456")
    # 使用密码 + 当前日期作为 salt，这样 token 每天都会变化
    salt = time.strftime("%Y-%m-%d")
    token_string = f"{SECRET_PASSWORD}:{salt}"
    return hashlib.sha256(token_string.encode()).hexdigest()[:16]

def verify_auth_token(token):
    """验证认证 token 是否有效"""
    if not token:
        return False
    return token == generate_auth_token()

def inject_auth_script():
    """注入 JavaScript 代码，用于读写 localStorage"""
    st.markdown("""
    <script>
        // 从 localStorage 读取认证状态
        function getAuthStatus() {
            return localStorage.getItem('app_authenticated') === 'true';
        }

        // 保存认证状态到 localStorage
        function setAuthStatus(status) {
            localStorage.setItem('app_authenticated', status ? 'true' : 'false');
        }

        // 清除认证状态
        function clearAuthStatus() {
            localStorage.removeItem('app_authenticated');
        }

        // 将状态同步到 Streamlit
        window.addEventListener('load', function() {
            if (getAuthStatus()) {
                // 通知 Streamlit 已认证
                window.parent.postMessage({type: 'streamlit:setComponentValue', value: true}, '*');
            }
        });
    </script>
    """, unsafe_allow_html=True)

# ================= 密码验证逻辑 =================
def check_password():
    """返回 True 代表验证通过，False 代表未通过"""

    # 1. 检查 URL 参数中的 token 是否有效（用于 localStorage 持久化）
    query_params = st.query_params
    token = query_params.get("token")
    if token and verify_auth_token(token):
        st.session_state["password_correct"] = True
        return True

    # 2. 如果已经验证过，直接放行
    if st.session_state.get("password_correct", False):
        return True

    # 3. 获取预设密码 (优先从环境变量获取，如果没有则默认 123456)
    # 启动 Docker 时可以通过 -e APP_PASSWORD=xxxx 来修改
    SECRET_PASSWORD = os.getenv("APP_PASSWORD", "123456")

    # 4. 显示登录界面
    st.title("🔒 请输入访问密码")

    # 使用 form 表单，这样按回车键也能提交
    with st.form("login_form"):
        password_input = st.text_input("密码", type="password")
        submit_button = st.form_submit_button("登录")

    if submit_button:
        if password_input == SECRET_PASSWORD:
            st.session_state["password_correct"] = True
            # 生成安全的 token 并设置 URL 参数
            auth_token = generate_auth_token()

            # 使用 Streamlit 原生方法设置 URL 参数
            st.query_params["token"] = auth_token

            # 使用 JavaScript 设置 localStorage（这个不影响跳转）
            components.html("""
            <script>
                localStorage.setItem('app_authenticated', 'true');
            </script>
            """, height=0)

            st.success("✅ 登录成功！")
            st.rerun()
        else:
            st.error("❌ 密码错误，请重试")

    return False

# ================= 核心业务逻辑 (原代码封装) =================
async def generate_audio_stream(text_list, rate_val, repeat_n, wait_repeat, wait_write):
    voice = "zh-CN-XiaoxiaoNeural"
    silence_repeat = AudioSegment.silent(duration=int(wait_repeat * 1000))
    silence_write = AudioSegment.silent(duration=int(wait_write * 1000))
    final_audio = AudioSegment.silent(duration=500)

    # 为当前 session 生成唯一 ID，避免多用户并发时临时文件冲突
    session_id = str(uuid.uuid4())[:8]

    progress_bar = st.progress(0)
    status_text = st.empty()
    total = len(text_list)

    for i, word in enumerate(text_list):
        status_text.text(f"正在生成 ({i+1}/{total}): {word} ...")

        temp_file = f"temp_{session_id}_{i}.mp3"
        try:
            communicate = edge_tts.Communicate(word, voice, rate=rate_val)
            await communicate.save(temp_file)

            word_sound = AudioSegment.from_mp3(temp_file)
            chunk = AudioSegment.empty()
            for r in range(repeat_n):
                chunk += word_sound
                if r < repeat_n - 1:
                    chunk += silence_repeat

            chunk += silence_write
            final_audio += chunk
            progress_bar.progress((i + 1) / total)
        finally:
            # 确保临时文件一定会被清理，即使发生异常
            if os.path.exists(temp_file):
                os.remove(temp_file)

    buffer = io.BytesIO()
    final_audio.export(buffer, format="mp3")
    return buffer

def main_app():
    # 这里放原来所有的 UI 代码
    st.title("📝 听写生成器")
    st.caption("基于微软 Edge-TTS (晓晓) + FFmpeg 构建")

    # 侧边栏
    with st.sidebar:
        st.header("⚙️ 设置")
        if st.button("🔒 退出登录"):
            st.session_state["password_correct"] = False

            # 清除 URL 参数
            st.query_params.clear()

            # 使用 JavaScript 清除 localStorage
            components.html("""
            <script>
                localStorage.removeItem('app_authenticated');
            </script>
            """, height=0)

            st.info("正在退出...")
            st.rerun()

        st.divider()
        rate_str = st.select_slider("语速", options=["-50%", "-30%", "-15%", "0%", "+10%"], value="-15%")
        repeat_count = st.number_input("每个词读几遍", 1, 5, 2)
        interval_repeat = st.number_input("读音间隔 (秒)", 0.0, 5.0, 1.0, 0.5)
        interval_write = st.number_input("写字留白 (秒)", 2.0, 20.0, 8.0, 1.0)

    # 主界面
    default_text = """
    1.手上 2.火山 3.水田 4.上去 5.三天
    6.大人 7.儿子 8.可是 9.竹叶 10.东西
    """

    # 使用 form 表单，支持 Enter 键提交
    with st.form("generate_form"):
        input_text = st.text_area("请输入要听写的词语", value=default_text.strip(), height=150)
        submit_generate = st.form_submit_button("🚀 开始生成听写音频", type="primary")

    if submit_generate:
        cleaned_words = re.findall(r'[\u4e00-\u9fa5]+', input_text)

        if not cleaned_words:
            st.error("没有检测到有效的中文词语。")
        else:
            st.info(f"识别到 {len(cleaned_words)} 个词语，开始生成...")
            try:
                mp3_buffer = asyncio.run(generate_audio_stream(
                    cleaned_words, rate_str, repeat_count, interval_repeat, interval_write
                ))
                st.success("✅ 生成完毕！")
                st.audio(mp3_buffer, format='audio/mp3')
                st.download_button("📥 下载 MP3", data=mp3_buffer, file_name="听写音频.mp3", mime="audio/mp3")
            except Exception as e:
                st.error(f"发生错误: {e}")

# ================= 程序入口 =================
if __name__ == "__main__":
    # 注入认证脚本
    inject_auth_script()

    # 只有通过密码检查，才执行 main_app
    if check_password():
        main_app()