from fastapi import FastAPI

app = FastAPI(
    title = "Flowops API",
    description= "Multi-tenant workflow management API",
    version="0.1.0"
)

@app.get("/")
def root():
    return {"message": "welcome to my project"}

@app.get("/health")
def health_check():
    return {"status":"healthy"}