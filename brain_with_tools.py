# brain_with_tools.py
import ollama
import webbrowser

# 1. Define the actual Python function
def open_website(url: str):
    print(f"[System] Opening browser to: {url}")
    webbrowser.open(url)
    return "Website opened successfully."

# 2. Map the tool name to the actual python function
tools_map = {
    'open_website': open_website
}

class AssistantBrain:
    def __init__(self):
        self.model = "llama3.1"
        self.messages = []
        
        # 3. Define the schema so Ollama knows the tool exists
        self.tools = [{
            'type': 'function',
            'function': {
                'name': 'open_website',
                'description': 'Open a specific website or URL in the default browser.',
                'parameters': {
                    'type': 'object',
                    'properties': {
                        'url': {
                            'type': 'string',
                            'description': 'The web address (URL) to open.',
                        },
                    },
                    'required': ['url'],
                },
            },
        }]

    def generate_response(self, user_input):
        self.messages.append({"role": "user", "content": user_input})
        
        # Call Ollama and pass the tools list
        response = ollama.chat(
            model=self.model,
            messages=self.messages,
            tools=self.tools  # Let the model know it can use tools
        )
        
        # Check if the model decided to call a tool
        if 'tool_calls' in response['message'] and response['message']['tool_calls']:
            for tool in response['message']['tool_calls']:
                function_name = tool['function']['name']
                arguments = tool['function']['arguments']
                
                if function_name in tools_map:
                    # Execute the local Python function
                    tool_result = tools_map[function_name](**arguments)
                    
                    # Send the result back to Ollama so it can formulate a final answer
                    self.messages.append(response['message'])
                    self.messages.append({
                        'role': 'tool',
                        'content': tool_result,
                        'name': function_name
                    })
                    
                    # Get final response from model after executing the tool
                    final_response = ollama.chat(model=self.model, messages=self.messages)
                    reply = final_response['message']['content']
                    self.messages.append({"role": "assistant", "content": reply})
                    return reply
        else:
            # Standard conversational response
            reply = response['message']['content']
            self.messages.append({"role": "assistant", "content": reply})
            return reply