from fastapi import FastAPI
from app.routers import auth, users, organizations, projects, tasks, comments, audit_logs







app = FastAPI(
    title = "Flowops API",
    description= "Multi-tenant workflow management API",
    version="0.1.0"
)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(organizations.router)
app.include_router(projects.router)
app.include_router(tasks.router)
app.include_router(comments.router)
app.include_router(audit_logs.router)

@app.get("/")
def root():
    return {"message": "welcome to my project"}

@app.get("/health")
def health_check():
    return {"status":"healthy"}