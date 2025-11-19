"""
Service Router: Listens to Azure Service Bus queue and routes messages to appropriate handlers.
Implements retry logic and dead-letter handling.
"""
import os
import json
import asyncio
import logging
import socket
from concurrent.futures import ThreadPoolExecutor
import aiohttp

try:
    from azure.servicebus import ServiceBusClient, ServiceBusMessage
    AZURE_SB_AVAILABLE = True
except ImportError:
    AZURE_SB_AVAILABLE = False

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
CREATIVE_TASK_URL = os.getenv("CREATIVE_TASK_URL", "http://creative-task:8001")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))

# Azure Service Bus Configuration
def get_connection_string():
    """Get Service Bus connection string with environment detection."""
    # Allow override via environment variable
    connection_str = os.environ.get('SERVICE_BUS_CONNECTION_STRING')
    if connection_str:
        return connection_str
    
    # Try to determine if we're running in a container that's part of the compose network
    try:
        socket.gethostbyname('servicebus-emulator')
        # If we can resolve it, use the container network
        host = "servicebus-emulator:5672"
    except socket.gaierror:
        # If we can't resolve it, use localhost with mapped port (DevContainer case)
        host = "localhost:5673"
    
    return f"Endpoint=sb://{host};SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=SAS_KEY_VALUE;UseDevelopmentEmulator=true"

SERVICE_BUS_CONNECTION_STRING = get_connection_string()
SERVICE_BUS_QUEUE_NAME = os.getenv("SERVICE_BUS_QUEUE_NAME", "queue.1")


def get_servicebus_client():
    """Create an Azure Service Bus client."""
    if not AZURE_SB_AVAILABLE:
        raise Exception("Azure Service Bus SDK not available")
    
    return ServiceBusClient.from_connection_string(SERVICE_BUS_CONNECTION_STRING)


async def process_message(message_body):
    """Process a single message from the queue."""
    try:
        # Parse message body
        message_data = json.loads(message_body)
        message_type = message_data.get("type")
        payload = message_data.get("payload")
        
        logger.info(f"Processing message type: {message_type}")
        
        # Route to appropriate handler
        if message_type == "generate_image":
            await handle_image_generation(payload)
        elif message_type == "summarize_document":
            await handle_document_summarization(payload)
        else:
            logger.warning(f"Unknown message type: {message_type}")
            return False
        
        return True
    except Exception as e:
        logger.error(f"Error processing message: {str(e)}")
        return False


async def handle_image_generation(payload):
    """Handle image generation request by calling the Creative Task service."""
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(
                f"{CREATIVE_TASK_URL}/generate-image",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"Image generated successfully: {result}")
                else:
                    error_text = await response.text()
                    logger.error(f"Image generation failed: {error_text}")
                    raise Exception(f"Image generation failed with status {response.status}")
        except asyncio.TimeoutError:
            logger.error("Image generation request timed out")
            raise
        except Exception as e:
            logger.error(f"Error calling creative task service: {str(e)}")
            raise


async def handle_document_summarization(payload):
    """Handle document summarization request by calling the Creative Task service."""
    async with aiohttp.ClientSession() as session:
        try:
            async with session.post(
                f"{CREATIVE_TASK_URL}/summarize-document",
                json=payload,
                timeout=aiohttp.ClientTimeout(total=120)
            ) as response:
                if response.status == 200:
                    result = await response.json()
                    logger.info(f"Document summarized successfully: {result}")
                else:
                    error_text = await response.text()
                    logger.error(f"Document summarization failed: {error_text}")
                    raise Exception(f"Document summarization failed with status {response.status}")
        except asyncio.TimeoutError:
            logger.error("Document summarization request timed out")
            raise
        except Exception as e:
            logger.error(f"Error calling creative task service: {str(e)}")
            raise


async def process_servicebus_message(message):
    """Process a Service Bus message."""
    try:
        logger.info(f"Received Service Bus message: {message.sequence_number}")
        
        # Get message body
        message_body = str(message)
        success = await process_message(message_body)
        
        if success:
            logger.info(f"Message {message.sequence_number} processed successfully")
            return True
        else:
            logger.warning(f"Message {message.sequence_number} processing failed")
            return False
            
    except Exception as e:
        logger.error(f"Error processing Service Bus message: {str(e)}")
        return False


def start_consuming():
    """Start consuming messages from Azure Service Bus queue."""
    while True:
        try:
            servicebus_client = get_servicebus_client()
            
            with servicebus_client:
                receiver = servicebus_client.get_queue_receiver(queue_name=SERVICE_BUS_QUEUE_NAME)
                
                with receiver:
                    logger.info(f"Service Router (Service Bus) started. Listening to queue: {SERVICE_BUS_QUEUE_NAME}")
                    logger.info("Waiting for messages. To exit press CTRL+C")
                    
                    for message in receiver.receive_messages(max_message_count=1, max_wait_time=5):
                        try:
                            # Process message asynchronously
                            loop = asyncio.new_event_loop()
                            asyncio.set_event_loop(loop)
                            
                            try:
                                success = loop.run_until_complete(process_servicebus_message(message))
                                
                                if success:
                                    # Complete the message (remove from queue)
                                    receiver.complete_message(message)
                                else:
                                    # Abandon the message (will be retried)
                                    receiver.abandon_message(message)
                                    
                            finally:
                                loop.close()
                                
                        except Exception as e:
                            logger.error(f"Error processing message: {str(e)}")
                            # Dead letter the message to prevent infinite loops
                            try:
                                receiver.dead_letter_message(message, reason="ProcessingError", error_description=str(e))
                            except:
                                # If dead lettering fails, abandon the message
                                receiver.abandon_message(message)
            
        except KeyboardInterrupt:
            logger.info("Service Router shutting down...")
            break
        except Exception as e:
            logger.error(f"Connection error: {str(e)}")
            logger.info("Retrying in 5 seconds...")
            asyncio.sleep(5)


async def main():
    """Main entry point for the service router."""
    logger.info("Starting Service Router (Azure Service Bus)...")
    logger.info(f"Using connection string: {SERVICE_BUS_CONNECTION_STRING}")
    
    if not AZURE_SB_AVAILABLE:
        logger.error("Azure Service Bus SDK not available. Please install: pip install azure-servicebus==7.14.0")
        return
    
    # Wait for Service Bus to be ready
    await asyncio.sleep(10)
    
    # Run the blocking consumer in a thread pool
    with ThreadPoolExecutor() as executor:
        try:
            await asyncio.get_event_loop().run_in_executor(executor, start_consuming)
        except KeyboardInterrupt:
            logger.info("Service Router shutting down...")
        except Exception as e:
            logger.error(f"Fatal error: {str(e)}")
            raise


if __name__ == "__main__":
    asyncio.run(main())