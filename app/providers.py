import base64
import httpx
from .schemas import ImageTags

class OllamaProvider:
    def __init__(self,base_url,vision_model,embedding_model,timeout=120):
        self.base_url=base_url.rstrip("/"); self.vision_model=vision_model; self.embedding_model=embedding_model; self.timeout=timeout

    def tag_image(self,path,expected_category):
        image=base64.b64encode(open(path,"rb").read()).decode("ascii")
        prompt=("Inspect the image and return ONLY JSON matching the requested schema. Identify the specific visible animal, "
                "not just its broad class. Allowed category labels are fox, wolf, dog, bear, deer. "
                f"The dataset's provisional label is {expected_category}; do not copy it unless visually supported. "
                "Set confidence below 0.70 when species is unclear. Do not claim details not visible.")
        schema=ImageTags.model_json_schema()
        with httpx.Client(timeout=self.timeout) as client:
            response=client.post(f"{self.base_url}/api/chat",json={"model":self.vision_model,"stream":False,"format":schema,"options":{"temperature":0},"messages":[{"role":"user","content":prompt,"images":[image]}]})
            response.raise_for_status(); raw=response.json()["message"]["content"]
        return ImageTags.model_validate_json(raw)

    def embed(self,text):
        with httpx.Client(timeout=self.timeout) as client:
            response=client.post(f"{self.base_url}/api/embed",json={"model":self.embedding_model,"input":text,"truncate":True})
            response.raise_for_status(); data=response.json()
        vector=data.get("embeddings",[None])[0]
        if not isinstance(vector,list) or not vector or not all(isinstance(x,(int,float)) for x in vector):
            raise ValueError("Ollama returned an invalid embedding")
        return [float(x) for x in vector]
