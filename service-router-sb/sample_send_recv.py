# Install the Azure Service Bus SDK for Python using following command prior to running the sample. Versions >=7.14.0 support Emulator.
# pip install azure-servicebus==7.14.0 

import os
from azure.servicebus import ServiceBusClient, ServiceBusMessage

# Check if running inside Docker container or on host
# If inside container, use container network name
# If on host, use localhost with mapped port
def get_connection_string():
    
    # Try to determine if we're running in a container that's part of the compose network
    # We check if we can resolve the servicebus-emulator hostname
    try:
        import socket
        socket.gethostbyname('servicebus-emulator')
        # If we can resolve it, use the container network
        host = "servicebus-emulator:5672"
    except socket.gaierror:
        # If we can't resolve it, use localhost with mapped port (DevContainer case)
        host = "localhost:5673"
    
    return f"Endpoint=sb://{host};SharedAccessKeyName=RootManageSharedAccessKey;SharedAccessKey=SAS_KEY_VALUE;UseDevelopmentEmulator=true"

CONNECTION_STR = get_connection_string()
QUEUE_NAME = "queue.1" 

def send_message(sender):
    message = ServiceBusMessage("Hello, Azure Service Bus!")
    sender.send_messages(message)
    print("Message sent:", message)

def receive_messages(receiver):
    with receiver:
        for msg in receiver.receive_messages(max_message_count=1, max_wait_time=5):
            print("Received message:", str(msg))
            receiver.complete_message(msg)

def main():
    print(f"Using connection string: {CONNECTION_STR}")
    print(f"Connecting to queue: {QUEUE_NAME}")
    
    try:
        servicebus_client = ServiceBusClient.from_connection_string(conn_str=CONNECTION_STR, logging_enable=True)

        with servicebus_client:
            sender = servicebus_client.get_queue_sender(queue_name=QUEUE_NAME)
            with sender:
                send_message(sender)

            receiver = servicebus_client.get_queue_receiver(queue_name=QUEUE_NAME)
            with receiver:
                receive_messages(receiver)
    except Exception as e:
        print(f"Error occurred: {e}")
        print("Make sure the Azure Service Bus Emulator is running and accessible.")
        raise

if __name__ == "__main__":
    main()