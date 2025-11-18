"""
Service Router: Listens to RabbitMQ queue and routes messages to appropriate handlers.
Implements retry logic and dead-letter handling.
"""
import os
import json
import asyncio
import logging
import pika
from concurrent.futures import ThreadPoolExecutor
import aiohttp

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Configuration
RABBITMQ_HOST = os.getenv("RABBITMQ_HOST", "message-queue")
RABBITMQ_PORT = int(os.getenv("RABBITMQ_PORT", "5672"))
RABBITMQ_USER = os.getenv("RABBITMQ_USER", "guest")
RABBITMQ_PASSWORD = os.getenv("RABBITMQ_PASSWORD", "guest")
QUEUE_NAME = os.getenv("QUEUE_NAME", "demo-queue")
CREATIVE_TASK_URL = os.getenv("CREATIVE_TASK_URL", "http://creative-task:8001")
MAX_RETRIES = int(os.getenv("MAX_RETRIES", "3"))


def get_rabbitmq_connection():
    """Create a RabbitMQ connection."""
    credentials = pika.PlainCredentials(RABBITMQ_USER, RABBITMQ_PASSWORD)
    parameters = pika.ConnectionParameters(
        host=RABBITMQ_HOST,
        port=RABBITMQ_PORT,
        credentials=credentials,
        heartbeat=600,
        blocked_connection_timeout=300
    )
    return pika.BlockingConnection(parameters)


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


def message_callback(ch, method, properties, body):
    """Callback function for processing RabbitMQ messages."""
    try:
        logger.info(f"Received message: {method.delivery_tag}")
        
        # Process the message asynchronously
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        
        try:
            success = loop.run_until_complete(process_message(body.decode('utf-8')))
            
            if success:
                # Acknowledge the message (remove from queue)
                ch.basic_ack(delivery_tag=method.delivery_tag)
                logger.info(f"Message {method.delivery_tag} processed successfully")
            else:
                # Reject and requeue the message for retry
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
                logger.warning(f"Message {method.delivery_tag} rejected for retry")
                
        finally:
            loop.close()
            
    except Exception as e:
        logger.error(f"Error in message callback: {str(e)}")
        # Reject the message without requeue to prevent infinite loops
        ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)


def start_consuming():
    """Start consuming messages from RabbitMQ queue."""
    while True:
        try:
            connection = get_rabbitmq_connection()
            channel = connection.channel()
            
            # Declare the queue (creates it if it doesn't exist)
            channel.queue_declare(queue=QUEUE_NAME, durable=True)
            
            # Set QoS to process one message at a time
            channel.basic_qos(prefetch_count=1)
            
            # Set up the consumer
            channel.basic_consume(
                queue=QUEUE_NAME,
                on_message_callback=message_callback
            )
            
            logger.info(f"Service Router started. Listening to queue: {QUEUE_NAME}")
            logger.info("Waiting for messages. To exit press CTRL+C")
            
            # Start consuming
            channel.start_consuming()
            
        except KeyboardInterrupt:
            logger.info("Service Router shutting down...")
            if 'channel' in locals():
                channel.stop_consuming()
            if 'connection' in locals():
                connection.close()
            break
        except Exception as e:
            logger.error(f"Connection error: {str(e)}")
            logger.info("Retrying in 5 seconds...")
            asyncio.sleep(5)


async def main():
    """Main entry point for the service router."""
    logger.info("Starting Service Router...")
    
    # Wait for RabbitMQ to be ready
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
