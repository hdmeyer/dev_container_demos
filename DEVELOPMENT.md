# 🚀 Dev Container Development Guide

Welcome to your multi-service development environment!

## 📁 Project Structure

```
/workspace/                    # Your main development workspace
├── api/                      # 🌐 API Service (FastAPI)
├── creative-task/           # 🎨 Creative Task Service  
├── service-router/          # 🔀 Service Router
├── .devcontainer/           # Dev container configuration
├── docker-compose.yml       # Services orchestration
└── .env                    # Environment variables
```

## 🛠️ Getting Started

### 1. Open Workspace File
Click on `dev-container-demo.code-workspace` in the file explorer to get a multi-folder view of all services.

### 2. Start All Services
```bash
# From the terminal in VS Code
docker-compose up -d
```

### 3. Monitor Services
```bash
# Check status
docker-compose ps

# View logs
docker-compose logs -f [service-name]
```

## 🌐 Service Endpoints

| Service | Port | URL | Description |
|---------|------|-----|-------------|
| API Service | 8000 | http://localhost:8000 | Main API endpoint |
| Creative Task | 8001 | http://localhost:8001 | Creative processing service |
| RabbitMQ AMQP | 5672 | amqp://localhost:5672 | Message queue |
| RabbitMQ UI | 15672 | http://localhost:15672 | Management interface (guest/guest) |

## 📝 Development Tips

### Working with Individual Services

**API Service** (`/workspace/api/`):
```bash
cd /workspace/api
# Install dependencies if needed
pip install -r requirements.txt
# Run locally for debugging
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

**Creative Task Service** (`/workspace/creative-task/`):
```bash
cd /workspace/creative-task  
# Similar commands for this service
```

**Service Router** (`/workspace/service-router/`):
```bash
cd /workspace/service-router
# Similar commands for this service
```

### Debugging
- Set breakpoints in your Python files
- VS Code will automatically detect the Python interpreter
- Use the integrated terminal for running commands

### Environment Variables
Edit `/workspace/.env` to configure:
- Azure OpenAI settings
- Storage account details
- Service Bus connection strings

## 🔧 Useful Commands

```bash
# Restart a specific service
docker-compose restart api

# View real-time logs
docker-compose logs -f api creative-task service-router

# Stop all services
docker-compose down

# Rebuild and restart
docker-compose up --build -d
```

## 🐰 RabbitMQ Management

Access the RabbitMQ management UI at http://localhost:15672
- Username: `guest`
- Password: `guest`

Here you can:
- Monitor queues and exchanges
- View message flows
- Debug message routing issues

## 📚 Next Steps

1. Open the workspace file for better navigation
2. Explore each service folder
3. Start the services with `docker-compose up -d`
4. Begin developing in your preferred service folder
5. Use the integrated terminal and debugging features

Happy coding! 🎉