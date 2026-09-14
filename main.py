# main.py
from brain import AssistantBrain

def main():
    brain = AssistantBrain()
    print("Tomi is active. Type 'exit' to quit.")
    
    while True:
        user_input = input("\nYou: ")
        if user_input.lower() == "exit":
            break
        
        response = brain.generate_response(user_input)
        print(f"\nTomi: {response}")

if __name__ == "__main__":
    main()