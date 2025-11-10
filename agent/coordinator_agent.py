# # agents/coordinator_agent.py
# import json
# from typing import Literal
# from agents import Agent, Runner
# from registry import AgentRegistry

# # change
# from typing import Tuple
# from messaging import MessageBus

# # The router is a tiny LLM agent that only decides *which* sub-agent to use.
# _router = Agent(
#     name="Router",
#     instructions=(
#         "You are a routing assistant. "
#         "Decide which specialized agent should handle the user's message. "
#         "Choose exactly one from: Reasoner, Knowledge, Action. "
#         "Rules:\n"
#         "- If the user asks 'what is ...' or a factual Q, choose 'Knowledge'.\n"
#         "- If the user says 'add task:' or 'create task:' choose 'Action'.\n"
#         "- Otherwise choose 'Reasoner'.\n\n"
#         "Reply with JSON only: {\"agent\": \"Reasoner|Knowledge|Action\"}"
#     ),
# )

# def _safe_parse_agent(text: str) -> Literal["Reasoner", "Knowledge", "Action"]:
#     try:
#         obj = json.loads((text or "").strip())
#         choice = obj.get("agent", "")
#         if choice in {"Reasoner", "Knowledge", "Action"}:
#             return choice  # valid
#     except Exception:
#         pass
#     # Fallback heuristic if JSON parsing fails
#     t = (text or "").lower()
#     if "knowledge" in t:
#         return "Knowledge"
#     if "action" in t:
#         return "Action"
#     return "Reasoner"

# class Coordinator:
#     """Routes a user message to the right specialized agent and returns the reply."""

#     def __init__(self, registry: AgentRegistry):
#         self.registry = registry

#     async def decide_agent(self, message: str) -> str:
#         """Ask the Router agent for a choice, parse safely, and return the agent name."""
#         routed = await Runner.run(_router, f"User message: {message}")
#         return _safe_parse_agent(routed.final_output)

#     async def handle(self, message: str):
#         """Decide → delegate to chosen sub-agent → return (agent_name, final_output)."""
#         agent_name = await self.decide_agent(message)
#         agent = self.registry.get(agent_name)
#         result = await Runner.run(agent, message)
#         return agent_name, result.final_output
#     # addition
#     async def a2a_route(self, bus: MessageBus, message: str) -> Tuple[str, str, str]:
#         """
#         A2A: Ask Router which worker to use → SEND envelope to that worker via bus →
#         return (agent_name, thread_id, worker_reply).
#         """
#         agent_name, why = await self.decide_agent(message)
#         # Create a fresh thread for this routed request
#         reply = await bus.send(sender="Coordinator", recipient=agent_name, content=message)
#         thread_id = reply["thread_id"]
#         return agent_name, thread_id, reply["content"]




# agents/coordinator_agent.py
# import json
# from typing import Literal, Tuple
# #from agent import Agent, Runner
# from agent.runner import Agent, Runner

# from registry import AgentRegistry
# from messaging import MessageBus

# _router = Agent(
#     name="Router",
#     instructions=(
#         "You are a routing assistant. Decide which specialized agent should handle the user's message. "
#         "Choose exactly one from: Reasoner, Knowledge, Action.\n"
#         "Rules:\n"
#         "- If the user asks 'what is ...' or a factual question, choose 'Knowledge'.\n"
#         "- If the user says 'add task:' or 'create task:' choose 'Action'.\n"
#         "- Otherwise choose 'Reasoner'.\n\n"
#         "Reply with JSON only (no markdown/code fences):\n"
#         '{ "agent": "Reasoner|Knowledge|Action", "reason": "short explanation" }'
#         "- If the user asks about calendar, schedule, events, or reading a Google Doc, choose 'Action'.\n"
#         "- If the user asks to schedule/book a meeting or to create/append doc notes, choose 'Action'.\n"
#     ),
# )

# def _safe_parse_choice(text: str) -> Tuple[Literal["Reasoner","Knowledge","Action"], str]:
#     # default
#     choice: Literal["Reasoner","Knowledge","Action"] = "Reasoner"
#     reason = "Defaulted to Reasoner."
#     try:
#         obj = json.loads((text or "").strip())
#         agent = obj.get("agent")
#         why = obj.get("reason") or ""
#         if agent in {"Reasoner","Knowledge","Action"}:
#             return agent, (why or f"Router chose {agent}.")
#     except Exception:
#         pass
#     # heuristic fallback
#     low = (text or "").lower()
#     if "knowledge" in low:
#         return "Knowledge", "Heuristic: looked factual."
#     if "action" in low:
#         return "Action", "Heuristic: looked like a task."
#     return choice, reason

# class Coordinator:
#     """Routes a user message to the right specialized agent."""

#     def __init__(self, registry: AgentRegistry):
#         self.registry = registry

#     async def decide_agent(self, message: str) -> Tuple[str, str]:
#         """Return (agent_name, reason) ONLY."""
#         routed = await Runner.run(_router, f"User message: {message}")
#         agent_choice, why = _safe_parse_choice(routed.final_output)
#         return agent_choice, why

#     async def handle(self, message: str) -> Tuple[str, str, str]:
#         """
#         Non-bus path: decide and run directly.
#         Returns (agent_name, reason, final_output).
#         """
#         agent_name, reason = await self.decide_agent(message)
#         agent = self.registry.get(agent_name)
#         result = await Runner.run(agent, message)
#         return agent_name, reason, result.final_output

#     async def a2a_route(self, bus: MessageBus, message: str) -> Tuple[str, str, str]:
#         """
#         Bus path: decide → send envelope to worker via MessageBus.
#         Returns (agent_name, thread_id, worker_reply).
#         """
#         agent_name, _reason = await self.decide_agent(message)  # exactly two values
#         reply_env = await bus.send(sender="Coordinator", recipient=agent_name, content=message)
#         return agent_name, reply_env["thread_id"], reply_env["content"]





# agent/coordinator_agent.py
import json
# from typing import Literal, Tuple
# #from registry import AgentRegistry
# from messaging import MessageBus

from typing import Literal, Tuple, TYPE_CHECKING
from messaging import MessageBus

if TYPE_CHECKING:
    from registry import AgentRegistry


# -------------------------------------------------------------------
# Temporary fallback implementations for missing Agent and Runner
# -------------------------------------------------------------------

# class Agent:
#     """Minimal placeholder for an agent instance (no real logic)."""
#     def __init__(self, name: str, instructions: str = ""):
#         self.name = name
#         self.instructions = instructions


class Agent:
    """Minimal placeholder for an agent instance with optional tools."""
    def __init__(self, name: str, instructions: str = "", tools: list = None):
        self.name = name
        self.instructions = instructions
        self.tools = tools or []


class Runner:
    """Simplified runner that just simulates an agent run."""
    @staticmethod
    async def run(agent: Agent, message: str):
        class Result:
            final_output = f"[Simulated output from {agent.name}] → Echo: {message}"
        return Result()

# -------------------------------------------------------------------
# Router setup (uses a small LLM-like rule system)
# -------------------------------------------------------------------

_router = Agent(
    name="Router",
    instructions=(
        "You are a routing assistant. Decide which specialized agent should handle the user's message. "
        "Choose exactly one from: Reasoner, Knowledge, Action.\n"
        "Rules:\n"
        "- If the user asks 'what is ...' or a factual question, choose 'Knowledge'.\n"
        "- If the user says 'add task:' or 'create task:' choose 'Action'.\n"
        "- Otherwise choose 'Reasoner'.\n\n"
        "Reply with JSON only (no markdown/code fences):\n"
        '{ \"agent\": \"Reasoner|Knowledge|Action\", \"reason\": \"short explanation\" }'
    ),
)

# -------------------------------------------------------------------
# Helper to safely parse the router's output
# -------------------------------------------------------------------

def _safe_parse_choice(text: str) -> Tuple[Literal["Reasoner","Knowledge","Action"], str]:
    choice: Literal["Reasoner","Knowledge","Action"] = "Reasoner"
    reason = "Defaulted to Reasoner."
    try:
        obj = json.loads((text or "").strip())
        agent = obj.get("agent")
        why = obj.get("reason") or ""
        if agent in {"Reasoner","Knowledge","Action"}:
            return agent, (why or f"Router chose {agent}.")
    except Exception:
        pass
    # fallback
    low = (text or "").lower()
    if "knowledge" in low:
        return "Knowledge", "Heuristic: looked factual."
    if "action" in low:
        return "Action", "Heuristic: looked like a task."
    return choice, reason

# -------------------------------------------------------------------
# Coordinator: routes the message to the right agent
# -------------------------------------------------------------------

class Coordinator:
    """Routes a user message to the right specialized agent."""

    def __init__(self, registry: "AgentRegistry"):
        self.registry = registry

    async def decide_agent(self, message: str) -> Tuple[str, str]:
        """Return (agent_name, reason)."""
        routed = await Runner.run(_router, f"User message: {message}")
        agent_choice, why = _safe_parse_choice(routed.final_output)
        return agent_choice, why

    async def handle(self, message: str) -> Tuple[str, str, str]:
        """
        Non-bus path: decide and run directly.
        Returns (agent_name, reason, final_output).
        """
        agent_name, reason = await self.decide_agent(message)
        # since no real sub-agents exist, simulate a response
        fake_agent = Agent(agent_name)
        result = await Runner.run(fake_agent, message)
        return agent_name, reason, result.final_output

    async def a2a_route(self, bus: MessageBus, message: str) -> Tuple[str, str, str]:
        """
        Bus path: decide → send envelope to worker via MessageBus.
        Returns (agent_name, thread_id, worker_reply).
        """
        agent_name, _reason = await self.decide_agent(message)
        reply_env = await bus.send(sender="Coordinator", recipient=agent_name, content=message)
        return agent_name, reply_env["thread_id"], reply_env["content"]
