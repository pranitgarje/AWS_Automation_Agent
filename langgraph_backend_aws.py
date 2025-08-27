import os
import boto3
from typing import TypedDict, Annotated, Optional, List, Dict, Any
from dotenv import load_dotenv
from contextlib import ExitStack

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langchain_core.pydantic_v1 import BaseModel, Field
from langchain_core.tools import tool
from langgraph.graph import StateGraph, END
from langgraph.graph.message import add_messages
from langgraph.checkpoint.sqlite import SqliteSaver
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

# ---------- MODEL ----------
model = ChatGoogleGenerativeAI(model="gemini-1.5-flash-latest", temperature=0)

# ---------- TOOL 1: LIST BUCKETS ----------
class ListS3BucketsInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None)
    aws_secret_access_key: Optional[str] = Field(None)

@tool(args_schema=ListS3BucketsInput)
def list_s3_buckets(aws_access_key_id: str, aws_secret_access_key: str) -> list:
    """List all S3 buckets in the AWS account."""
    try:
        s3_client = boto3.client(
            "s3",
            aws_access_key_id=aws_access_key_id,
            aws_secret_access_key=aws_secret_access_key
        )
        response = s3_client.list_buckets()
        return [bucket['Name'] for bucket in response.get('Buckets', [])]
    except Exception as e:
        return [f"An error occurred: {type(e).__name__}: {str(e)}"]

# ---------- TOOL 2: CREATE BUCKET ----------
class CreateBucketInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None)
    aws_secret_access_key: Optional[str] = Field(None)
    bucket_name: str = Field(..., description="Unique name for the new S3 bucket.")
    region: str = Field(..., description="AWS region for the S3 bucket, e.g., ap-south-1.")

class CreateBucketOutput(BaseModel):
    status: str
    bucket_name: str
    region: str

@tool(args_schema=CreateBucketInput)
def create_s3_bucket(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    bucket_name: str,
    region: str
) -> CreateBucketOutput:
    """Create a new S3 bucket in a specific AWS region."""
    s3_client = boto3.client(
        "s3",
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key,
        region_name=region
    )
    try:
        create_args = {"Bucket": bucket_name}
        if region != "us-east-1":
            create_args["CreateBucketConfiguration"] = {"LocationConstraint": region}
        s3_client.create_bucket(**create_args)
        return CreateBucketOutput(
            status="Bucket created successfully.",
            bucket_name=bucket_name,
            region=region
        )
    except Exception as e:
        return CreateBucketOutput(
            status=f"Error: {str(e)}",
            bucket_name=bucket_name,
            region=region
        )

# ---------- TOOL 3: DELETE BUCKET ----------
class DeleteBucketInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None)
    aws_secret_access_key: Optional[str] = Field(None)
    bucket_name: str

class DeleteBucketOutput(BaseModel):
    status: str
    bucket_name: str

@tool(args_schema=DeleteBucketInput)
def delete_s3_bucket(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    bucket_name: str
) -> DeleteBucketOutput:
    """Delete an S3 bucket and its contents."""
    s3 = boto3.resource(
        "s3",
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    bucket = s3.Bucket(bucket_name)
    try:
        # Delete all objects and versions
        bucket.objects.all().delete()
        bucket.object_versions.all().delete()
        bucket.delete()
        return DeleteBucketOutput(
            status="Bucket and all contents deleted successfully.",
            bucket_name=bucket_name
        )
    except Exception as e:
        return DeleteBucketOutput(
            status=f"Error: {str(e)}",
            bucket_name=bucket_name
        )

# ---------- TOOL 4: CREATE IAM USER ----------
class CreateIAMUserInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None)
    aws_secret_access_key: Optional[str] = Field(None)
    user_name: str

class CreateIAMUserOutput(BaseModel):
    status: str
    user_arn: str

@tool(args_schema=CreateIAMUserInput)
def create_iam_user(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    user_name: str
) -> CreateIAMUserOutput:
    """Create an IAM user."""
    client = boto3.client(
        'iam',
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    try:
        response = client.create_user(UserName=user_name)
        return CreateIAMUserOutput(
            status="User created successfully.",
            user_arn=response['User']['Arn']
        )
    except Exception as e:
        return CreateIAMUserOutput(
            status=f"Error: {str(e)}",
            user_arn=""
        )

# ---------- TOOL 5: DELETE IAM USER ----------
class DeleteIAMUserInput(BaseModel):
    aws_access_key_id: Optional[str] = Field(None)
    aws_secret_access_key: Optional[str] = Field(None)
    user_name: str

class DeleteIAMUserOutput(BaseModel):
    status: str
    user_name: str

@tool(args_schema=DeleteIAMUserInput)
def delete_iam_user(
    aws_access_key_id: str,
    aws_secret_access_key: str,
    user_name: str
) -> DeleteIAMUserOutput:
    """Delete an IAM user."""
    client = boto3.client(
        'iam',
        aws_access_key_id=aws_access_key_id,
        aws_secret_access_key=aws_secret_access_key
    )
    try:
        client.delete_user(UserName=user_name)
        return DeleteIAMUserOutput(
            status="IAM user deleted successfully.",
            user_name=user_name
        )
    except Exception as e:
        return DeleteIAMUserOutput(
            status=f"Error: {str(e)}",
            user_name=user_name
        )

# ---------- TOOLS LIST ----------
TOOLS = [list_s3_buckets, create_s3_bucket, delete_s3_bucket, create_iam_user, delete_iam_user]
TOOLS_BY_NAME = {t.name: t for t in TOOLS}
model_with_tools = model.bind_tools(TOOLS)

# ---------- STATE ----------
class AgentState(TypedDict):
    messages: Annotated[List[BaseMessage], add_messages]
    aws_access_key_id: Optional[str]
    aws_secret_access_key: Optional[str]

# ---------- NODES ----------
def agent_node(state: AgentState) -> Dict[str, Any]:
    messages = state["messages"]
    ai = model_with_tools.invoke(messages)
    return {"messages": [ai]}

def action_node(state: AgentState) -> Dict[str, Any]:
    last: AIMessage = state["messages"][-1]
    tool_messages: List[ToolMessage] = []
    for call in last.tool_calls or []:
        name = call["name"]
        args = dict(call.get("args") or {})

        # Inject AWS creds
        if name in ("list_s3_buckets", "create_s3_bucket", "delete_s3_bucket", "create_iam_user", "delete_iam_user"):
            if "aws_access_key_id" not in args and state.get("aws_access_key_id"):
                args["aws_access_key_id"] = state["aws_access_key_id"]
            if "aws_secret_access_key" not in args and state.get("aws_secret_access_key"):
                args["aws_secret_access_key"] = state["aws_secret_access_key"]

        tool = TOOLS_BY_NAME.get(name)
        if not tool:
            tool_messages.append(ToolMessage(content=f"Unknown tool: {name}", tool_call_id=call["id"]))
            continue

        try:
            result = tool.invoke(args)
            content = str(result)
        except Exception as e:
            content = f"Tool {name} failed: {type(e).__name__}: {str(e)}"
        tool_messages.append(ToolMessage(content=content, tool_call_id=call["id"]))
    return {"messages": tool_messages}

def should_continue(state: AgentState) -> str:
    last = state["messages"][-1]
    if isinstance(last, AIMessage) and last.tool_calls:
        return "continue"
    return "end"

# ---------- GRAPH ----------
graph = StateGraph(AgentState)
graph.add_node("agent", agent_node)
graph.add_node("action", action_node)
graph.set_entry_point("agent")
graph.add_conditional_edges("agent", should_continue, {"continue": "action", "end": END})
graph.add_edge("action", "agent")

# ---------- CHECKPOINTER ----------
DB_FILE = "chatbot_aws.db"
stack = ExitStack()
checkpointer = stack.enter_context(SqliteSaver.from_conn_string(DB_FILE))

chatbot = graph.compile(checkpointer=checkpointer)
