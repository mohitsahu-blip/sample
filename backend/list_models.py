import google.generativeai as genai

genai.configure(api_key="AIzaSyB7dFxnlOhPsP7Y_zYMnHfCrBzrQfYt6mc")

for m in genai.list_models():
    if 'generateContent' in m.supported_generation_methods:
        print(m.name)
