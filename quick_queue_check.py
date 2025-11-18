#!/usr/bin/env python3
"""
Quick RabbitMQ Queue Inspector
"""

import json
import pika

def inspect_queue():
    print("🔍 Inspecting RabbitMQ demo-queue...")
    
    try:
        # Connect to RabbitMQ
        connection = pika.BlockingConnection(
            pika.ConnectionParameters(host='localhost', port=5672)
        )
        channel = connection.channel()
        
        # Declare queue
        channel.queue_declare(queue='demo-queue', durable=True)
        
        # Get queue info
        method = channel.queue_declare(queue='demo-queue', durable=True, passive=True)
        message_count = method.method.message_count
        
        print(f"Queue has {message_count} messages")
        
        if message_count > 0:
            print("\n Peeking at messages:")
            
            # Peek at first few messages
            for i in range(min(5, message_count)):
                method, properties, body = channel.basic_get(
                    queue='demo-queue', 
                    auto_ack=False
                )
                
                if method:
                    print(f"\n  Message {i+1}:")
                    try:
                        data = json.loads(body.decode('utf-8'))
                        print(f"    Type: {data.get('type', 'unknown')}")
                        print(f"    Prompt: {data.get('payload', {}).get('prompt', 'N/A')}")
                        print(f"    Size: {data.get('payload', {}).get('size', 'N/A')}")
                    except:
                        print(f"    Raw: {body.decode('utf-8')[:100]}...")
                    
                    # Put message back
                    channel.basic_nack(delivery_tag=method.delivery_tag, requeue=True)
        else:
            print("📭 Queue is empty")
            
        connection.close()
        
    except Exception as e:
        print(f"❌ Error: {e}")

if __name__ == "__main__":
    inspect_queue()