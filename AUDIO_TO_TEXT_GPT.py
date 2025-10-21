"""
AUDIO_TO_TEXT_GPT
"""

#!/usr/bin/env python
# coding: utf-8

# In[3]:


from pydub import AudioSegment
direc_in = r"C:\Users\HP\Downloads\Tony Ulwick – Put Jobs-To-Be-Done Theory Into Practice With Outcome-Driven Innovation.mp4"
direc_out = r"C:\Users\HP\Downloads\Tony Ulwick – Put Jobs-To-Be-Done Theory Into Practice With Outcome-Driven Innovation.txt"

def dividir_audio(direc_in):
    song = AudioSegment.from_mp3(direc_in)

    # PyDub handles time in milliseconds
    min_10 = 10 * 60 * 1000
    min_20 =  min_10*2
    min_30 = min_10*3
    min_40 =  min_10*4
    min_50 =  min_10*5

    minutos_10 = song[:min_10]
    minutos_20 = song[min_10:min_20]
    minutos_30 = song[min_20:min_30]
    minutos_40 = song[min_30:min_40]
    minutos_50 = song[min_40:]

    minutos_10.export("C:\\Users\\HP\\Desktop\\CARINE\\ minutos_10.mp3", format="mp3")
    minutos_20.export("C:\\Users\\HP\\Desktop\\CARINE\\ minutos_20.mp3", format="mp3")
    minutos_30.export("C:\\Users\\HP\\Desktop\\CARINE\\ minutos_30.mp3", format="mp3")
    minutos_40.export("C:\\Users\\HP\\Desktop\\CARINE\\ minutos_40.mp3", format="mp3")
    minutos_50.export("C:\\Users\\HP\\Desktop\\CARINE\ minutos_50.mp3", format="mp3")


dividir_audio(direc_in)


# In[5]:


from pydub import AudioSegment
from openai import OpenAI


def extraer_texto():
    client = OpenAI(api_key="YOUR_API_KEY_HERE")

    direcciones =["C:\\Users\\HP\\Desktop\\CARINE\\ minutos_10.mp3", 
                   "C:\\Users\\HP\\Desktop\\CARINE\\ minutos_20.mp3",
                   "C:\\Users\\HP\\Desktop\\CARINE\\ minutos_30.mp3",
                    "C:\\Users\\HP\\Desktop\\CARINE\\ minutos_40.mp3",
                    "C:\\Users\\HP\\Desktop\\CARINE\ minutos_50.mp3"]
    full_text = ""
    for direc in direcciones:
        audio_file= open(direc, "rb")
        transcription = client.audio.transcriptions.create(model="whisper-1",file=audio_file)
        texto = transcription.text
        full_text += " " + texto
    print(full_text)
    return full_text
extraer_texto


# In[ ]:





# In[2]:


from moviepy.editor import VideoFileClip

def convert_mp4_to_mp3(input_video_path, output_audio_path):
    # Cargar el video
    video = VideoFileClip(input_video_path)

    # Extraer el audio y guardarlo como MP3
    video.audio.write_audiofile(output_audio_path)

    print(f"Conversión completa: {output_audio_path}")

# Ejemplo de uso
input_video_path = r"C:\Users\HP\Videos\Movavi Screen Recorder\BUSINESS MODEL CANVAS\1.- SEGMENTO DE CLIENTES.mp4"
output_audio_path = r"C:\Users\HP\Videos\Movavi Screen Recorder\BUSINESS MODEL CANVAS\1.- SEGMENTO DE CLIENTES.mp3"

convert_mp4_to_mp3(input_video_path, output_audio_path)


# In[7]:


from pydub import AudioSegment
from openai import OpenAI


def extraer_texto(direc):
    client = OpenAI(api_key="YOUR_API_KEY_HERE")

    direcciones = direc
    audio_file= open(direc, "rb")
    transcription = client.audio.transcriptions.create(model="whisper-1",file=audio_file)
    texto = transcription.text
    print(texto)
    return texto
direc = r"C:\Users\HP\Downloads\Tony Ulwick – Put Jobs-To-Be-Done Theory Into Practice With Outcome-Driven Innovation.mp4"
extraer_texto(direc)


# In[24]:


from moviepy.editor import VideoFileClip
from pydub import AudioSegment
from openai import OpenAI
from docx import Document


def convert_mp4_to_text(input_video_path, output_audio_path,output_text_path, api_key):
    client = OpenAI(api_key=api_key)
    video = VideoFileClip(input_video_path)
    audio_file=video.audio.write_audiofile(output_audio_path)
    audio_file= open(output_audio_path, "rb")
    transcription = client.audio.transcriptions.create(model="whisper-1",file=audio_file)
    texto = transcription.text

    doc = Document()
    doc.add_paragraph(texto)
    doc.save("output_text_path")
    print(texto)
    #print("El texto ha sido guardado en archivo_word.docx")




input_video_path = r"C:\Users\HP\Videos\Movavi Screen Recorder\BUSINESS MODEL CANVAS\1.- SEGMENTO DE CLIENTES.mp4"
output_audio_path = "C:\\Users\\HP\\Videos\\Movavi Screen Recorder\\BUSINESS MODEL CANVAS\\texto_videos\\audio.mp3"
output_text_path = "C:\\Users\\HP\\Videos\\Movavi Screen Recorder\\BUSINESS MODEL CANVAS\\texto_videos\\segmento.txt"
api_key="YOUR_API_KEY_HERE"

convert_mp4_to_text(input_video_path, output_audio_path,output_text_path, api_key)







# In[ ]:






if __name__ == "__main__":
    pass
