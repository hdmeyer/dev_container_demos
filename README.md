# DevContainer Demo with RabbitMQ

A complete containerized demo showcasing microservices architecture with RabbitMQ messaging, Azure OpenAI integration, and optimized DevContainer development workflow.

## 🏗️ Architecture

This demo consists of four main components:

1. **API Layer** (Port 8000): FastAPI service that accepts requests and enqueues messages
2. **Message Queue**: RabbitMQ 4.2.0 with management UI (Ports 5672, 15672)
3. **Service Router**: Background worker that processes messages and routes to services
4. **Creative Task Service** (Port 8001): Azure OpenAI integration (DALL-E for images, GPT for summaries)

```
┌─────────────┐      ┌──────────────────┐      ┌─────────────────┐
│   API       │─────▶│   RabbitMQ 4.2   │─────▶│ Service Router │
│   Layer     │      │  Message Queue   │      │                 │
│  (Port 8000)│      │  (Port 5672)     │      └────────┬────────┘
└─────────────┘      └──────────────────┘               │
                                                         ▼
                                                 ┌───────────────┐
                                                 │ Creative Task │
                                                 │   Service     │
                                                 │ (Port 8001)   │
                                                 └───────────────┘
```

## 📦 Project Structure

```
dev_container_demos/
├── api/                      # API Layer module
├── service-router/           # Message processor
├── creative-task/            # Azure OpenAI integration
├── generated_images/         # Auto-saved generated images
├── .devcontainer/            # DevContainer configuration
├── docker-compose.yml        # Services orchestration
├── .env                      # Environment variables
├── test_flow.py              # Simple API testing
├── quick_queue_check.py      # Quick queue status check
└── README.md
```

## 🚀 Quick Start

### Prerequisites

- Docker Desktop
- Visual Studio Code with Dev Containers extension
- Azure OpenAI API access

### Setup

1. **Open in DevContainer**
   ```bash
   # Clone and open in VS Code
   code .
   # Press F1 → "Dev Containers: Reopen in Container"
   ```

2. **Configure environment**
   ```bash
   # .env file should already exist with your Azure OpenAI credentials
   # Verify settings:
   cat .env
   ```

3. **Start all services**
   ```bash
   docker-compose up -d
   ```

4. **Test the flow**
   ```bash
   python test_flow.py
   ```

## 🧪 Testing & Debugging

### 1. Quick API Test
```bash
# Simple test script with environment loading
python test_flow.py
```

### 2. RabbitMQ Message Inspection
```bash

# Quick queue status check
python quick_queue_check.py
```

### 3. Manual API Testing
```bash
# Generate an image
curl -X POST http://localhost:8000/generate-image \
  -H "Content-Type: application/json" \
  -d '{
    "prompt": "A futuristic city at sunset", 
    "size": "1024x1024"
  }'

# Check API health
curl http://localhost:8000/health
```

## 📸 Generated Images

All generated images are automatically saved to:
- **Container path**: `/app/outputs/`
- **Local workspace**: `./generated_images/`
- **Filename format**: `YYYYMMDD_HHMMSS_prompt.png`

Example: `20241118_143052_A_futuristic_city_at_sunset.png`

## 🔧 Development Tools

### RabbitMQ Management UI
- **URL**: http://localhost:15672
- **Credentials**: guest/guest
- **Version**: 4.2.0 (upgraded for enhanced UI)

### Troubleshooting
- **Browser cache issues**: Use VS Code Simple Browser (`Ctrl+Shift+P` → "Simple Browser")
- **Container logs**: `docker-compose logs -f [service-name]`
- **Queue debugging**: Run `python rabbitmq_debugger.py` for real-time queue inspection

## 📋 API Endpoints

### Health Check
```bash
GET http://localhost:8000/health
```

### Image Generation
```bash
POST http://localhost:8000/generate-image
{
  "prompt": "Your image description",
  "size": "1024x1024"  # Optional: 256x256, 512x512, 1024x1024
}
```

### Status Tracking
```bash
GET http://localhost:8000/status/{task_id}
```

## 🔬 Development & Debugging

### Environment Setup
All services run in Docker, while your development environment is in a DevContainer for optimal resource usage and no port conflicts.

### Workflow Commands
```bash
# Start services
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f [service-name]

# Stop services
docker-compose down
```

### Common Issues & Solutions

1. **RabbitMQ UI not showing queues**: Clear browser cache or use Simple Browser
2. **Images not saving**: Check `./generated_images/` directory exists
3. **Azure OpenAI errors**: Verify `.env` file configuration
4. **Container startup issues**: Run `docker-compose down && docker-compose up -d`

## 🏆 Features

- ✅ Microservices architecture with RabbitMQ messaging
- ✅ Azure OpenAI DALL-E integration
- ✅ Auto-saving generated images locally
- ✅ DevContainer development environment
- ✅ Comprehensive debugging tools
- ✅ Real-time queue monitoring
- ✅ Simple testing scripts

## 📚 File Descriptions

- `test_flow.py`: Basic API testing with environment loading
- `debug_test.py`: Local Azure OpenAI debugging (no containers)
- `rabbitmq_debugger.py`: Interactive queue inspector and real-time monitor
- `quick_queue_check.py`: Simple queue status checker

## 📄 License

MIT License - Feel free to use this demo for learning and development purposes!
