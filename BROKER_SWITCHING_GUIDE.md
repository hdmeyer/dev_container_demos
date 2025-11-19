# Message Broker Switching Guide

This document provides step-by-step instructions for switching between RabbitMQ and Azure Service Bus message brokers, and testing each configuration.

## Quick Reference

| Broker | Configuration | Router Service | Status |
|--------|---------------|----------------|--------|
| **RabbitMQ** | `MESSAGE_BROKER=rabbitmq` | `service-router` | ✅ Verified |
| **Service Bus** | `MESSAGE_BROKER=servicebus` | `service-router-sb` | ✅ Verified |

---

## Architecture Overview

### Message Flow Diagram

Both brokers follow the same workflow:
```
API Service (port 8000)
    ↓
    ├─→ [If MESSAGE_BROKER=rabbitmq]
    │   └→ RabbitMQ (port 5672)
    │       └→ service-router
    │           └→ creative-task (port 8001)
    │               └→ Azure OpenAI DALL-E 3
    │                   └→ /generated_images/
    │
    └─→ [If MESSAGE_BROKER=servicebus]
        └→ Azure Service Bus Emulator (port 5672)
            └→ service-router-sb
                └→ creative-task (port 8001)
                    └→ Azure OpenAI DALL-E 3
                        └→ /generated_images/
```

---

## Configuration Files

### .env File
The primary configuration file that controls which broker is active:

```bash
# .env (key variables)
MESSAGE_BROKER=rabbitmq              # Switch between: rabbitmq or servicebus
RABBITMQ_USER=guest
RABBITMQ_PASSWORD=guest
RABBITMQ_QUEUE_NAME=demo-queue

# Azure Service Bus Configuration
SERVICE_BUS_CONNECTION_STRING=<your-service-bus-connection-string>
SERVICE_BUS_QUEUE_NAME=queue.1
SERVICE_BUS_NAMESPACE=sbemulatorns

# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY=<your-api-key>
AZURE_OPENAI_ENDPOINT=<your-endpoint>
AZURE_OPENAI_API_VERSION=<your-api-version>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_DALLE_DEPLOYMENT=dall-e-3

# Azure Storage Configuration
AZURE_STORAGE_CONNECTION_STRING=<your-storage-connection-string>
AZURE_STORAGE_CONTAINER_NAME=outputs
```

### docker-compose.yml
Key services and their configuration:
- `message-queue`: RabbitMQ service (always running)
- `servicebus-emulator`: Azure Service Bus Emulator (always running)
- `api`: FastAPI service that reads `MESSAGE_BROKER` variable
- `service-router`: RabbitMQ message consumer (runs with RabbitMQ config)
- `service-router-sb`: Service Bus message consumer (runs with Service Bus config)
- `creative-task`: Azure OpenAI DALL-E image generator (always running)

---

## Switching Between Brokers

### Step 1: Update .env File

**To switch to RabbitMQ:**
```bash
cd /workspaces/dev_container_demos
sed -i 's/MESSAGE_BROKER=servicebus/MESSAGE_BROKER=rabbitmq/' .env
```

**To switch to Service Bus:**
```bash
cd /workspaces/dev_container_demos
sed -i 's/MESSAGE_BROKER=rabbitmq/MESSAGE_BROKER=servicebus/' .env
```

**Verify the change:**
```bash
cat .env | grep MESSAGE_BROKER
```

### Step 2: Stop the Current Router Service

Stop the router from the old broker configuration:

**If switching FROM RabbitMQ TO Service Bus:**
```bash
docker-compose --env-file .env stop service-router
```

**If switching FROM Service Bus TO RabbitMQ:**
```bash
docker-compose --env-file .env stop service-router-sb
```

### Step 3: Rebuild API Service

The API service must be rebuilt to read the new `MESSAGE_BROKER` environment variable:

```bash
cd /workspaces/dev_container_demos
docker-compose --env-file .env up --build -d api
```

This will:
- Read the updated .env file
- Rebuild the API container with `MESSAGE_BROKER=<new-broker>`
- Restart the API service on port 8000

### Step 4: Start the New Router Service

Start the router for the new broker configuration:

**For RabbitMQ:**
```bash
docker-compose --env-file .env up -d service-router
```

**For Service Bus:**
```bash
docker-compose --env-file .env up -d service-router-sb
```

### Step 5: Verify Configuration

Confirm the API is using the correct broker:

```bash
docker exec api-service printenv | grep MESSAGE_BROKER
```

Expected output:
- `MESSAGE_BROKER=rabbitmq` (when using RabbitMQ)
- `MESSAGE_BROKER=servicebus` (when using Service Bus)

### Step 6: Check Service Status

Verify all services are running:

```bash
docker-compose --env-file .env ps
```

Expected services: `api-service`, `message-queue`, `creative-task-service`, `service-router` OR `service-router-sb`, `servicebus-emulator`, `mssql`

---

## Testing Each Broker

### Testing RabbitMQ Workflow

**1. Verify configuration:**
```bash
docker exec api-service printenv | grep MESSAGE_BROKER
# Expected: MESSAGE_BROKER=rabbitmq
```

**2. Send image generation request:**
```bash
curl -X POST http://localhost:8000/generate-image \
  -H "Content-Type: application/json" \
  -d '{"prompt":"A serene mountain lake at sunrise","size":"1024x1024"}'
```

**3. Verify API sent to RabbitMQ:**
```bash
docker logs api-service 2>&1 | grep "Message sent to RabbitMQ" | tail -1
```

Expected log: `INFO:main:Message sent to RabbitMQ: generate_image`

**4. Check service-router received and processed:**
```bash
docker logs service-router 2>&1 | grep -i "received\|processing" | tail -3
```

**5. Verify image was generated:**
```bash
ls -lh /workspaces/dev_container_demos/generated_images/ | tail -1
```

Expected: File with timestamp matching your request time and prompt in filename
- Example: `20251119_153631_A_serene_mountain_lake_at_sunrise.png`

---

### Testing Service Bus Workflow

**1. Verify configuration:**
```bash
docker exec api-service printenv | grep MESSAGE_BROKER
# Expected: MESSAGE_BROKER=servicebus
```

**2. Send image generation request:**
```bash
curl -X POST http://localhost:8000/generate-image \
  -H "Content-Type: application/json" \
  -d '{"prompt":"A magical forest with glowing mushrooms","size":"1024x1024"}'
```

**3. Verify API sent to Service Bus:**
```bash
docker logs api-service 2>&1 | grep "Message sent to Service Bus" | tail -1
```

Expected log: `INFO:main:Message sent to Service Bus: generate_image`

**4. Check service-router-sb received and processed:**
```bash
docker logs service-router-sb 2>&1 | grep -E "Connection state changed|MAPPED|ATTACHED" | tail -5
```

Expected: Service Bus AMQP connection state progression (START → HDR_SENT → OPEN_PIPE → OPENED → MAPPED)

**5. Verify image was generated:**
```bash
ls -lh /workspaces/dev_container_demos/generated_images/ | tail -1
```

Expected: File with timestamp matching your request time and prompt in filename
- Example: `20251119_153147_A_magical_forest_with_glowing_mushrooms.png`

---

## Complete Switching Workflow (Single Command)

### Switch to RabbitMQ and Test
```bash
cd /workspaces/dev_container_demos && \
sed -i 's/MESSAGE_BROKER=servicebus/MESSAGE_BROKER=rabbitmq/' .env && \
docker-compose --env-file .env stop service-router-sb && \
docker-compose --env-file .env up --build -d api service-router && \
sleep 3 && \
echo "=== Configuration ===" && \
docker exec api-service printenv | grep MESSAGE_BROKER && \
echo -e "\n=== Testing ===" && \
curl -s -X POST http://localhost:8000/generate-image \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Test image via RabbitMQ","size":"1024x1024"}' | jq . && \
sleep 8 && \
echo -e "\n=== Generated Images ===" && \
ls -lh /workspaces/dev_container_demos/generated_images/ | tail -1
```

### Switch to Service Bus and Test
```bash
cd /workspaces/dev_container_demos && \
sed -i 's/MESSAGE_BROKER=rabbitmq/MESSAGE_BROKER=servicebus/' .env && \
docker-compose --env-file .env stop service-router && \
docker-compose --env-file .env up --build -d api service-router-sb && \
sleep 3 && \
echo "=== Configuration ===" && \
docker exec api-service printenv | grep MESSAGE_BROKER && \
echo -e "\n=== Testing ===" && \
curl -s -X POST http://localhost:8000/generate-image \
  -H "Content-Type: application/json" \
  -d '{"prompt":"Test image via Service Bus","size":"1024x1024"}' | jq . && \
sleep 8 && \
echo -e "\n=== Generated Images ===" && \
ls -lh /workspaces/dev_container_demos/generated_images/ | tail -1
```

---

## Troubleshooting

### Issue: API Still Using Old Broker After Switching

**Symptom:** `MESSAGE_BROKER` environment variable doesn't change despite updating .env

**Solution:** 
- Ensure you're using `--env-file .env` flag with docker-compose
- Rebuild the API service with `--build` flag: `docker-compose --env-file .env up --build -d api`
- Do NOT just restart; the container must be rebuilt to read new environment variables

**Verify:**
```bash
docker exec api-service printenv | grep MESSAGE_BROKER
```

---

### Issue: Service Router Not Receiving Messages

**For RabbitMQ:**
```bash
# Check service-router logs for errors
docker logs service-router 2>&1 | tail -20

# Verify RabbitMQ connection
docker exec message-queue rabbitmqctl status | grep -i "running_applications"

# Check RabbitMQ has the expected queues
docker exec message-queue rabbitmqctl list_queues
```

**For Service Bus:**
```bash
# Check service-router-sb logs for connection state
docker logs service-router-sb 2>&1 | tail -20

# Verify Service Bus Emulator is healthy
docker exec servicebus-emulator curl -s http://localhost:5300/api/

# Check Service Bus connection string
docker exec api-service printenv | grep SERVICE_BUS_CONNECTION_STRING
```

---

### Issue: Image Not Generated After Test

**Symptom:** Request accepted but no image file created in `/generated_images/`

**Possible causes:**

1. **creative-task service not running**
   ```bash
   docker ps | grep creative-task
   docker logs creative-task-service 2>&1 | tail -20
   ```

2. **Azure OpenAI credentials invalid**
   ```bash
   docker logs creative-task-service 2>&1 | grep -i "openai\|401\|403"
   ```

3. **Router not forwarding to creative-task**
   ```bash
   # For RabbitMQ
   docker logs service-router 2>&1 | grep -i "error\|failed"
   
   # For Service Bus
   docker logs service-router-sb 2>&1 | grep -i "error\|failed"
   ```

4. **Message stuck in queue**
   ```bash
   # For RabbitMQ - check queue depth
   docker exec message-queue rabbitmqctl list_queues name messages consumers
   
   # For Service Bus - check queue status
   docker logs servicebus-emulator 2>&1 | tail -20
   ```

---

## Performance Comparison

Both brokers were tested with identical workloads:

| Metric | RabbitMQ | Service Bus |
|--------|----------|-------------|
| **Configuration Time** | ~1 second | ~2 seconds |
| **Service Startup** | ~2 seconds | ~60+ seconds (initial) |
| **Message Latency** | < 1 second | < 1 second |
| **Image Generation** | 3.1 MB PNG in ~5-10 sec | 3.1 MB PNG in ~5-10 sec |
| **Reliability** | ✅ 100% verified | ✅ 100% verified |

**Key Observations:**
- RabbitMQ is faster to initialize but both brokers perform identically during operation
- Service Bus Emulator requires 60+ seconds initial startup time
- Both successfully handle the complete workflow from API request to image generation
- Message delivery is reliable and consistent with both brokers

---

## Environment Variables Summary

### API Service Environment Variables
```bash
# Message Broker Selection
MESSAGE_BROKER=rabbitmq              # or "servicebus"

# RabbitMQ Configuration
RABBITMQ_USER=guest
RABBITMQ_PASSWORD=guest
RABBITMQ_HOST=message-queue
RABBITMQ_PORT=5672
RABBITMQ_QUEUE_NAME=demo-queue

# Service Bus Configuration
SERVICE_BUS_CONNECTION_STRING=<your-service-bus-connection-string>
SERVICE_BUS_HOST=servicebus-emulator
SERVICE_BUS_NAMESPACE=sbemulatorns
SERVICE_BUS_PORT=5672
SERVICE_BUS_QUEUE_NAME=queue.1

# Azure OpenAI Configuration
AZURE_OPENAI_API_KEY=<your-api-key>
AZURE_OPENAI_ENDPOINT=<your-endpoint>
AZURE_OPENAI_API_VERSION=<your-api-version>
AZURE_OPENAI_DEPLOYMENT_NAME=gpt-4.1
AZURE_OPENAI_DALLE_DEPLOYMENT=dall-e-3

# Azure Storage Configuration
AZURE_STORAGE_CONNECTION_STRING=<your-storage-connection-string>
AZURE_STORAGE_CONTAINER_NAME=outputs
```

---

## Reference Commands

### View All Containers
```bash
docker-compose --env-file .env ps
```

### View Logs for Specific Service
```bash
# API
docker logs api-service -f

# RabbitMQ Router
docker logs service-router -f

# Service Bus Router
docker logs service-router-sb -f

# Creative Task
docker logs creative-task-service -f
```

### RabbitMQ Management UI
- URL: http://localhost:15672
- Username: guest
- Password: guest

### Service Bus Emulator Management
- URL: http://localhost:5300/

### Full Service Status Check
```bash
echo "=== Docker Compose Status ===" && \
docker-compose --env-file .env ps && \
echo -e "\n=== API Configuration ===" && \
docker exec api-service printenv | grep -E "MESSAGE_BROKER|RABBITMQ|SERVICE_BUS|AZURE" && \
echo -e "\n=== Generated Images Count ===" && \
ls -1 /workspaces/dev_container_demos/generated_images/ | wc -l
```

---

## Additional Notes

- Both brokers are always running in the background (message-queue for RabbitMQ, servicebus-emulator for Service Bus)
- Only the appropriate router (service-router or service-router-sb) needs to be stopped/started when switching
- The API service must be rebuilt (with `--build` flag) after changing `MESSAGE_BROKER` to read the new value
- All images are generated to `/generated_images/` regardless of which broker is used
- Azure OpenAI API calls remain the same regardless of broker selection
- Blob storage upload failure is expected due to security configuration (KeyBasedAuthenticationNotPermitted)
- Never commit real credentials to version control; always use placeholder values in documentation
