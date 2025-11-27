"""
LangGraph workflow for AI-driven dependency resolution.

Defines the agent workflow graph:
1. Agent node: LLM decides which tool to call
2. Tool node: Execute selected tool
3. Conditional routing: Continue or end based on tool results
"""

import json
import operator
from typing import Dict, Any, List, TypedDict, Annotated

from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, ToolMessage
from langgraph.graph import StateGraph, END
from langgraph.prebuilt import ToolNode

from .ollama_wrapper import OllamaChatModel
from .tools import create_tools


class AgentState(TypedDict):
    """
    State passed between workflow nodes.
    
    Attributes:
        messages: Conversation history (accumulated via operator.add)
        requirements: Original requirements string
    """
    messages: Annotated[List[BaseMessage], operator.add]
    requirements: str


def create_workflow(model: OllamaChatModel = None, tools: List = None):
    """
    Create the LangGraph workflow for dependency resolution.
    
    Args:
        model: OllamaChatModel instance (creates default if None)
        tools: List of tools (creates default if None)
        
    Returns:
        Compiled LangGraph application
    """
    if model is None:
        model = OllamaChatModel(temperature=0.0, stream=False)
    
    if tools is None:
        tools = create_tools()
    
    # Bind tools to model
    model_with_tools = model.bind_tools(tools)
    
    def call_agent(state: AgentState) -> Dict[str, Any]:
        """
        Agent node: LLM decides next action.
        
        The agent receives the conversation history and decides whether to:
        - Call a tool (analyze, detect, solve)
        - Provide final summary
        """
        system_prompt = """You are a Python dependency resolution expert.

**WORKFLOW:**

1. First, call analyze_dependencies to parse requirements and fetch package info
2. Then, call detect_conflicts to identify version conflicts
3. Finally, call solve_csp to find a valid solution
4. Summarize the results for the user

You MUST output "TOOL_CALL: <tool_name>" on its own line to invoke a tool.

Example:
TOOL_CALL: analyze_dependencies
"""
        
        messages = [HumanMessage(content=system_prompt)] + state["messages"]
        response = model.invoke(messages)
        
        # Manual tool call parsing (for simple Ollama models)
        if "TOOL_CALL:" in response.content:
            import re
            match = re.search(r"TOOL_CALL:\s*(\w+)", response.content)
            if match:
                tool_name = match.group(1)
                response.tool_calls = [{
                    "name": tool_name,
                    "args": {"requirements": state.get("requirements", "")},
                    "id": f"call_{tool_name}"
                }]
        
        return {"messages": [response]}
    
    def should_continue(state: AgentState) -> str:
        """
        Router: Decide whether to continue to tools or end.
        
        Args:
            state: Current agent state
            
        Returns:
            "tools" if agent wants to call a tool, "end" otherwise
        """
        last_message = state["messages"][-1]
        
        if hasattr(last_message, 'tool_calls') and last_message.tool_calls:
            return "tools"
        
        return "end"
    
    # Create tool execution node
    tool_node = ToolNode(tools)
    
    # Build graph
    workflow = StateGraph(AgentState)
    
    # Add nodes
    workflow.add_node("agent", call_agent)
    workflow.add_node("tools", tool_node)
    
    # Set entry point
    workflow.set_entry_point("agent")
    
    # Add edges
    workflow.add_conditional_edges(
        "agent",
        should_continue,
        {
            "tools": "tools",
            "end": END
        }
    )
    workflow.add_edge("tools", "agent")
    
    # Compile and return
    return workflow.compile()


def resolve_dependencies(requirements: str, verbose: bool = True):
    """
    Main function to resolve dependencies using the AI agent workflow.
    
    Args:
        requirements: Multi-line string of package requirements
        verbose: Whether to print detailed progress
        
    Returns:
        Dictionary with solution if found, None otherwise
        
    Example:
        >>> solution = resolve_dependencies('''
        ... django>=4.0
        ... requests>=2.25
        ... ''')
        >>> print(solution['install_command'])
    """
    if verbose:
        print("=" * 70)
        print("CSP DEPENDENCY RESOLVER - AI-POWERED")
        print("=" * 70)
        print(f"\nRequirements:\n{requirements}\n")
        print("-" * 70)
    
    # Create workflow
    app = create_workflow()
    
    # Initial state
    initial_state = {
        "messages": [
            HumanMessage(content=f"Resolve these Python dependencies:\n{requirements}")
        ],
        "requirements": requirements
    }
    
    # Execute workflow
    step = 0
    final_solution = None
    
    for state_update in app.stream(initial_state):
        step += 1
        
        for node_name, node_output in state_update.items():
            if verbose:
                print(f"\n[Step {step}] Node: {node_name}")
                print("-" * 70)
            
            if "messages" in node_output:
                for msg in node_output["messages"]:
                    if isinstance(msg, AIMessage):
                        if verbose:
                            print(f"Agent: {msg.content[:300]}...")
                        
                        if hasattr(msg, 'tool_calls') and msg.tool_calls:
                            for tc in msg.tool_calls:
                                if verbose:
                                    print(f"  → Calling: {tc['name']}")
                    
                    elif isinstance(msg, ToolMessage):
                        try:
                            result = json.loads(msg.content)
                            
                            if verbose:
                                print(f"Result: {json.dumps(result, indent=2)[:500]}...")
                            
                            # Capture final solution
                            if result.get("solution_found"):
                                final_solution = result
                        except:
                            if verbose:
                                print(f"Result: {msg.content[:500]}...")
    
    if verbose:
        print("\n" + "=" * 70)
        print("RESOLUTION COMPLETE")
        print("=" * 70)
        
        if final_solution:
            print("\n✅ SOLUTION FOUND:")
            for pkg, version in final_solution.get("packages", {}).items():
                print(f"  • {pkg}: {version}")
            print(f"\nInstall command:")
            print(f"  {final_solution.get('install_command', 'N/A')}")
        else:
            print("\n❌ NO SOLUTION FOUND")
            print("The dependency constraints are over-constrained.")
    
    return final_solution
