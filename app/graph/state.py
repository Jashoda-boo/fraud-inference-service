from typing import Annotated, Sequence
from typing_extensions import TypedDict
from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages

# Simple merge reducer function
def merge_dicts(left: dict, right: dict) -> dict:
    new_dict = dict(left)
    new_dict.update(right)
    return new_dict

class FraudSystemState(TypedDict):
    messages: Annotated[Sequence[BaseMessage], add_messages]
    # Uses the native, built-in dict keyword safely
    extracted_data: Annotated[dict, merge_dicts]