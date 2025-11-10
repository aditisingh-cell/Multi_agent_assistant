import os, uuid, json, asyncio
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

from registry import AgentRegistry
from agent.coordinator_agent import Coordinator
from agent.reasoner_agent import reasoner
from agent.knowledge_agent import knowledge
from agent.action_agent import action
from mcp.session_store import get_session_store

st.sidebar.info("External tools loaded safely")



def get_session_id() -> str:
    """Use ?sid=... in URL to separate sessions."""
    qp = st.query_params
    if "sid" in qp and qp["sid"]:
        return str(qp["sid"])

    if "sid" not in st.session_state:
        st.session_state["sid"] = str(uuid.uuid4())
        st.query_params["sid"] = st.session_state["sid"]
    return st.session_state["sid"]



STORE = get_session_store()
SESSION_ID = get_session_id()
BUCKET = STORE.get_bucket(SESSION_ID)

st.set_page_config(page_title="AgentKit: Multi-Agent Cloud Sessions", layout="wide")
st.title(" Enable Multi-Agent Sessions in Cloud Environments")

st.caption(f" Session ID: {SESSION_ID}")


def require(var_name):
    val = os.getenv(var_name) or (st.secrets.get(var_name) if hasattr(st, "secrets") else None)
    if not val:
        st.error(f"Missing secret: {var_name}. Add it in .env or Streamlit Secrets.")
        st.stop()
    return val

OPENAI_API_KEY = require("OPENAI_API_KEY")
masked = OPENAI_API_KEY[:4] + "..." + OPENAI_API_KEY[-4:]
st.caption(f" OpenAI key loaded: {masked}")


def _build_registry() -> AgentRegistry:
    reg = AgentRegistry()
    reg.register(reasoner)
    reg.register(knowledge)
    reg.register(action)
    return reg

def _build_coordinator(registry: AgentRegistry) -> Coordinator:
    return Coordinator(registry=registry)

if "registry" not in st.session_state:
    st.session_state["registry"] = _build_registry()
if "coordinator" not in st.session_state:
    st.session_state["coordinator"] = _build_coordinator(st.session_state["registry"])
# if "chat" not in st.session_state:
#     st.session_state["chat"] = BUCKET.get("chat", [])
if "chat" not in st.session_state:
    st.session_state["chat"] = BUCKET.get("chat", [])
    
    if "chat" in BUCKET:
        st.session_state["chat"] = BUCKET["chat"]


async def _handle_user_message(message: str) -> str:
    coord = st.session_state["coordinator"]
    agent_name, reason, final_output = await coord.handle(message)
    header = f" Routed to **{agent_name}** (why: {reason})"
    return f"{header}\n\n{final_output or '(no output)'}"

def app_handle_user_input(message: str) -> str:
    try:
        return asyncio.run(_handle_user_message(message))
    except RuntimeError:
        loop = asyncio.new_event_loop()
        try:
            return loop.run_until_complete(_handle_user_message(message))
        finally:
            loop.close()
    except Exception as e:
        return f" Error while processing your request:\n\n```\n{e}\n```"


st.divider()
st.subheader(" Chat")


for m in st.session_state.chat:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])


user_msg = st.chat_input("Type your message…")
if user_msg:
    st.session_state.chat.append({"role": "user", "content": user_msg})
    with st.chat_message("user"):
        st.markdown(user_msg)

    with st.chat_message("assistant"):
        with st.spinner("Thinking…"):
            reply = app_handle_user_input(user_msg)
        st.markdown(reply)

    st.session_state.chat.append({"role": "assistant", "content": reply})

    BUCKET["chat"] = st.session_state.chat
    STORE.save_bucket(SESSION_ID, BUCKET)


    # st.session_state.chat.append({"role": "assistant", "content": reply})
    # BUCKET["chat"] = st.session_state.chat  # persist in-memory


with st.sidebar:
    st.subheader("Session Tools")
    st.write("Session ID:", SESSION_ID)

    if st.button(" New Session Link"):
        new_id = str(uuid.uuid4())
        st.code(f"{st.get_url()}?sid={new_id}", language="text")

    if st.button(" Clear Chat"):
        st.session_state.chat = []
        BUCKET["chat"] = []
        st.rerun()

    if st.button("Export Chat as JSON"):
        payload = json.dumps({"sid": SESSION_ID, "chat": st.session_state.chat}, indent=2, ensure_ascii=False)
        st.download_button("Download chat.json", payload, file_name=f"chat_{SESSION_ID}.json", mime="application/json")

    uploaded = st.file_uploader("Import chat.json", type=["json"])
    if uploaded:
        try:
            data = json.loads(uploaded.read().decode("utf-8"))
            st.session_state.chat = data.get("chat", [])
            st.success("Chat imported successfully!")
            st.rerun()
        except Exception as e:
            st.error(f"Import failed: {e}")

st.caption("Each unique session ID represents an isolated multi-agent workspace.")
