import google.generativeai as genai
import os

os.environ["GOOGLE_API_KEY"] = "AIzaSyBT7HdajtSErs5qZdwx2JdLoqVXnIQ7RcM" # Paste your key here
genai.configure(api_key=os.environ["GOOGLE_API_KEY"])

print("Listing available models...")
for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(m.name)