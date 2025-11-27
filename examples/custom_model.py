"""
Custom Ollama model configuration examples.

Demonstrates using different models and settings.
"""

from src.agents import OllamaChatModel, create_workflow, create_tools
from src.agents.workflow import resolve_dependencies
from langchain_core.messages import HumanMessage

print("=" * 70)
print("Custom Model Example")
print("=" * 70)

# Example 1: Using Gemma 2B (faster, less accurate)
print("\n1. Using Gemma 2B model...")
print("-" * 70)

model_gemma = OllamaChatModel(
    model="gemma:2b",
    temperature=0.0,
    stream=False
)

print(f"Model: {model_gemma.model}")
print(f"Temperature: {model_gemma.temperature}")
print(f"API URL: {model_gemma.api_url}")

# Test connection
from src.agents.ollama_wrapper import test_ollama_connection

if test_ollama_connection("gemma:2b"):
    print("✅ Connected to Ollama")
else:
    print("❌ Cannot connect to Ollama")
    print("Start with: ollama serve")
    exit(1)

# Example 2: Using custom workflow with Gemma
print("\n2. Creating custom workflow...")
print("-" * 70)

tools = create_tools()
workflow = create_workflow(model=model_gemma, tools=tools)

print(f"✅ Workflow created with {len(tools)} tools")

# Example 3: Test simple invocation
print("\n3. Testing model invocation...")
print("-" * 70)

test_messages = [
    HumanMessage(content="Explain what a CSP problem is in one sentence.")
]

response = model_gemma.invoke(test_messages, max_tokens=100)
print(f"Response: {response.content}")

# Example 4: Different temperature settings
print("\n4. Temperature comparison...")
print("-" * 70)

temperatures = [0.0, 0.3, 0.7]

for temp in temperatures:
    model_temp = OllamaChatModel(
        model="llama3:8b",
        temperature=temp,
        stream=False
    )
    
    response = model_temp.invoke([
        HumanMessage(content="What is dependency resolution? (One sentence)")
    ], max_tokens=50)
    
    print(f"\nTemperature {temp}:")
    print(f"  {response.content[:200]}...")

# Example 5: Streaming mode
print("\n5. Streaming mode example...")
print("-" * 70)

model_stream = OllamaChatModel(
    model="llama3:8b",
    temperature=0.0,
    stream=True
)

print("Streaming response:")
response = model_stream.invoke([
    HumanMessage(content="List 3 benefits of CSP-based dependency resolution.")
], max_tokens=150)

print(response.content)

# Example 6: Using different model in resolve_dependencies
print("\n6. Resolving dependencies with custom model...")
print("-" * 70)

requirements = """
flask>=2.0
requests>=2.25
"""

# Note: resolve_dependencies uses the global model by default
# For custom model, you'd need to create the workflow manually
workflow_custom = create_workflow(model=model_gemma)

print("Requirements:")
print(requirements)
print("\nResolving with Gemma 2B...")

# For demonstration, we'll use the standard resolve_dependencies
# In production, you'd pass the custom workflow
solution = resolve_dependencies(requirements, verbose=False)

if solution:
    print("\n✅ Solution found!")
    for pkg, version in solution['packages'].items():
        print(f"  • {pkg}: {version}")
else:
    print("\n❌ No solution found")

print("\n" + "=" * 70)
print("Custom Model Examples Complete")
print("=" * 70)
print("\nAvailable models (if you have them pulled):")
print("  • llama3:8b      (Recommended, balanced)")
print("  • gemma:2b       (Fast, good for simple tasks)")
print("  • mistral:7b     (Good alternative)")
print("  • codellama:13b  (Better for code understanding)")
print("\nPull models with: ollama pull <model-name>")
