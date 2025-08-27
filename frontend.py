# improved_streamlit_app.py

import streamlit as st
from backend import get_tool_info_simple, execute_tool_with_params, get_available_operations

# ---------- App Configuration ----------
st.set_page_config(page_title="AWS Agent - Improved", layout="wide")
st.title("🤖 AWS Operations Agent (Improved)")

# Session state initialization
if "conversation_history" not in st.session_state:
    st.session_state.conversation_history = []
if "current_tool_info" not in st.session_state:
    st.session_state.current_tool_info = None
if "aws_access_key" not in st.session_state:
    st.session_state.aws_access_key = ""
if "aws_secret_key" not in st.session_state:
    st.session_state.aws_secret_key = ""

# Sidebar for AWS credentials
with st.sidebar:
    st.header("🔑 AWS Credentials")
    
    aws_access_key = st.text_input(
        "AWS Access Key ID", 
        value=st.session_state.aws_access_key,
        type="password"
    )
    aws_secret_key = st.text_input(
        "AWS Secret Access Key", 
        value=st.session_state.aws_secret_key,
        type="password"
    )
    
    if st.button("💾 Save Credentials", use_container_width=True):
        if aws_access_key and aws_secret_key:
            st.session_state.aws_access_key = aws_access_key
            st.session_state.aws_secret_key = aws_secret_key
            st.success("✅ Credentials saved!")
        else:
            st.warning("⚠️ Please provide both keys")
    
    st.divider()
    
    # Show available operations
    st.header("📋 Available Operations")
    with st.expander("Click to see all operations", expanded=False):
        operations = get_available_operations()
        for op in operations:
            st.write(f"• {op}")
    
    st.divider()
    
    if st.button("🗑️ Clear All", use_container_width=True):
        st.session_state.conversation_history = []
        st.session_state.current_tool_info = None
        st.rerun()

# Main content area
col1, col2 = st.columns([2, 1])

with col1:
    st.header("💬 Conversation")
    
    # Display conversation history
    for entry in st.session_state.conversation_history:
        if entry["type"] == "user":
            with st.chat_message("user"):
                st.write(entry["content"])
        elif entry["type"] == "assistant":
            with st.chat_message("assistant"):
                st.write(entry["content"])
        elif entry["type"] == "result":
            with st.chat_message("assistant"):
                st.success(f"**Result:** {entry['content']}")

with col2:
    st.header("🔧 Tool Parameters")
    
    # Show current tool information if available
    if st.session_state.current_tool_info:
        tool_info = st.session_state.current_tool_info
        
        st.subheader(f"📋 {tool_info['tool_name'].replace('_', ' ').title()}")
        st.write(tool_info['tool_description'])
        
        # Create form for parameter input
        with st.form("parameter_form"):
            st.write("**Parameters:**")
            
            user_params = {}
            
            # Add AWS credentials automatically
            user_params["aws_access_key_id"] = st.session_state.aws_access_key
            user_params["aws_secret_access_key"] = st.session_state.aws_secret_key
            
            # Create input fields for each parameter (excluding AWS credentials)
            for param in tool_info['parameters']:
                if param['name'] not in ['aws_access_key_id', 'aws_secret_access_key']:
                    
                    # Show parameter details
                    required_text = "🔴 Required" if param['required'] else "🔵 Optional"
                    st.write(f"**{param['name']}** ({required_text})")
                    
                    if param['description']:
                        st.caption(param['description'])
                    
                    # Create input field
                    default_value = param.get('default', '')
                    if param['name'] == 'region' and not default_value:
                        default_value = 'us-east-1'
                    
                    user_params[param['name']] = st.text_input(
                        f"Enter {param['name']}:",
                        value=str(default_value),
                        key=f"param_{param['name']}"
                    )
            
            # Form buttons
            col_exec, col_cancel = st.columns(2)
            
            with col_exec:
                execute_btn = st.form_submit_button("▶️ Execute", use_container_width=True)
            
            with col_cancel:
                cancel_btn = st.form_submit_button("❌ Cancel", use_container_width=True)
            
            # Handle form submission
            if execute_btn:
                # Validate AWS credentials
                if not st.session_state.aws_access_key or not st.session_state.aws_secret_key:
                    st.error("⚠️ Please set AWS credentials first!")
                else:
                    # Check required parameters
                    missing_params = []
                    for param in tool_info['parameters']:
                        if param['required'] and param['name'] not in ['aws_access_key_id', 'aws_secret_access_key']:
                            if not user_params.get(param['name']):
                                missing_params.append(param['name'])
                    
                    if missing_params:
                        st.error(f"⚠️ Missing required parameters: {', '.join(missing_params)}")
                    else:
                        # Execute the tool
                        with st.spinner(f"Executing {tool_info['tool_name']}..."):
                            result = execute_tool_with_params(tool_info['tool_name'], user_params)
                        
                        # Add result to conversation
                        st.session_state.conversation_history.append({
                            "type": "result",
                            "content": result
                        })
                        
                        # Clear current tool
                        st.session_state.current_tool_info = None
                        st.rerun()
            
            if cancel_btn:
                st.session_state.current_tool_info = None
                st.rerun()
    
    else:
        st.info("🎯 Select an operation to see parameters here")
        
        # Quick action buttons
        st.subheader("⚡ Quick Actions")
        
        if st.button("📋 List Buckets", use_container_width=True):
            tool_info = get_tool_info_simple("list s3 buckets")
            if tool_info:
                st.session_state.current_tool_info = tool_info
                st.session_state.conversation_history.append({
                    "type": "user", 
                    "content": "List S3 buckets"
                })
                st.session_state.conversation_history.append({
                    "type": "assistant",
                    "content": "I'll help you list your S3 buckets. Please confirm the execution."
                })
                st.rerun()
        
        if st.button("🪣 Create Bucket", use_container_width=True):
            tool_info = get_tool_info_simple("create s3 bucket")
            if tool_info:
                st.session_state.current_tool_info = tool_info
                st.session_state.conversation_history.append({
                    "type": "user",
                    "content": "Create S3 bucket"
                })
                st.session_state.conversation_history.append({
                    "type": "assistant",
                    "content": "I'll help you create an S3 bucket. Please fill in the required parameters."
                })
                st.rerun()
        
        if st.button("👤 Create User", use_container_width=True):
            tool_info = get_tool_info_simple("create iam user")
            if tool_info:
                st.session_state.current_tool_info = tool_info
                st.session_state.conversation_history.append({
                    "type": "user",
                    "content": "Create IAM user"
                })
                st.session_state.conversation_history.append({
                    "type": "assistant",
                    "content": "I'll help you create an IAM user. Please fill in the required parameters."
                })
                st.rerun()

# Input area at the bottom
st.divider()

# Only show input if no tool is currently being configured
if not st.session_state.current_tool_info:
    st.header("💭 Ask for AWS Operations")
    
    user_input = st.chat_input("Type your request (e.g., 'create bucket', 'list buckets', 'delete user')")
    
    if user_input:
        # Add user message to conversation
        st.session_state.conversation_history.append({
            "type": "user",
            "content": user_input
        })
        
        # Get tool information using simple keyword matching
        tool_info = get_tool_info_simple(user_input)
        
        if tool_info:
            st.session_state.current_tool_info = tool_info
            
            # Add assistant response
            st.session_state.conversation_history.append({
                "type": "assistant",
                "content": f"I found the operation **{tool_info['tool_name'].replace('_', ' ').title()}** for your request. Please fill in the parameters on the right side."
            })
        else:
            # No tools found
            st.session_state.conversation_history.append({
                "type": "assistant",
                "content": "I couldn't identify a specific operation for that request. Try using keywords like:\n- 'list buckets' or 'show buckets'\n- 'create bucket' or 'new bucket'\n- 'delete bucket' or 'remove bucket'\n- 'create user' or 'new user'\n- 'delete user' or 'remove user'"
            })
        
        st.rerun()

else:
    st.info("👉 Please complete the operation parameters on the right side first")

# Example prompts if conversation is empty
if not st.session_state.conversation_history and not st.session_state.current_tool_info:
    st.subheader("💡 Try These Examples")
    
    col1, col2, col3 = st.columns(3)
    
    example_prompts = [
        ("📋 List my buckets", "list s3 buckets"),
        ("🪣 Create a bucket", "create s3 bucket"),
        ("🗑️ Delete a bucket", "delete s3 bucket"),
        ("👤 Create IAM user", "create iam user"),
        ("❌ Delete IAM user", "delete iam user")
    ]
    
    for i, (button_text, prompt) in enumerate(example_prompts):
        col = [col1, col2, col3][i % 3]
        
        with col:
            if st.button(button_text, use_container_width=True):
                st.session_state.conversation_history.append({
                    "type": "user", 
                    "content": button_text.replace("📋 ", "").replace("🪣 ", "").replace("🗑️ ", "").replace("👤 ", "").replace("❌ ", "")
                })
                
                tool_info = get_tool_info_simple(prompt)
                if tool_info:
                    st.session_state.current_tool_info = tool_info
                    st.session_state.conversation_history.append({
                        "type": "assistant",
                        "content": f"I found the operation **{tool_info['tool_name'].replace('_', ' ').title()}** for your request. Please fill in the parameters on the right side."
                    })
                st.rerun()