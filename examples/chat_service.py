"""Chat service example using py-micro."""

import asyncio
import json
from datetime import datetime
from typing import Dict, List, Set
import py_micro as micro


class ChatService:
    """Chat service implementation."""
    
    def __init__(self):
        """Initialize chat service."""
        self.name = "chat-service"
        self.version = "1.0.0"
        self.address = "localhost:8080"
        self.rooms: Dict[str, Set[str]] = {}  # room -> set of user IDs
        self.messages: Dict[str, List[Dict]] = {}  # room -> list of messages
        self.handlers = {}
    
    async def init(self):
        """Initialize service."""
        # Register handlers
        self.handlers["join_room"] = self.join_room
        self.handlers["leave_room"] = self.leave_room
        self.handlers["send_message"] = self.send_message
        self.handlers["get_messages"] = self.get_messages
        self.handlers["list_rooms"] = self.list_rooms
        
        micro.logger.info("Chat service initialized")
    
    def handle(self, method: str, handler):
        """Register handler."""
        self.handlers[method] = handler
    
    async def start(self):
        """Start service."""
        micro.logger.info(f"Starting {self.name} on {self.address}")
        # In a real implementation, this would start the server
    
    async def stop(self):
        """Stop service."""
        micro.logger.info(f"Stopping {self.name}")
    
    async def join_room(self, request: Dict) -> Dict:
        """Join a chat room."""
        user_id = request.get("user_id")
        room_id = request.get("room_id")
        
        if not user_id or not room_id:
            return {"error": "user_id and room_id required"}
        
        if room_id not in self.rooms:
            self.rooms[room_id] = set()
            self.messages[room_id] = []
        
        self.rooms[room_id].add(user_id)
        
        # Broadcast join event
        await self.broadcast(room_id, {
            "type": "user_joined",
            "user_id": user_id,
            "timestamp": datetime.utcnow().isoformat()
        })
        
        return {"success": True, "room_id": room_id, "users": list(self.rooms[room_id])}
    
    async def leave_room(self, request: Dict) -> Dict:
        """Leave a chat room."""
        user_id = request.get("user_id")
        room_id = request.get("room_id")
        
        if not user_id or not room_id:
            return {"error": "user_id and room_id required"}
        
        if room_id in self.rooms:
            self.rooms[room_id].discard(user_id)
            
            # Broadcast leave event
            await self.broadcast(room_id, {
                "type": "user_left",
                "user_id": user_id,
                "timestamp": datetime.utcnow().isoformat()
            })
        
        return {"success": True}
    
    async def send_message(self, request: Dict) -> Dict:
        """Send a message to a room."""
        user_id = request.get("user_id")
        room_id = request.get("room_id")
        message = request.get("message")
        
        if not all([user_id, room_id, message]):
            return {"error": "user_id, room_id, and message required"}
        
        if room_id not in self.rooms:
            return {"error": "Room not found"}
        
        if user_id not in self.rooms[room_id]:
            return {"error": "User not in room"}
        
        msg = {
            "id": f"{user_id}_{datetime.utcnow().timestamp()}",
            "user_id": user_id,
            "message": message,
            "timestamp": datetime.utcnow().isoformat()
        }
        
        self.messages[room_id].append(msg)
        
        # Broadcast message
        await self.broadcast(room_id, {
            "type": "new_message",
            "message": msg
        })
        
        return {"success": True, "message_id": msg["id"]}
    
    async def get_messages(self, request: Dict) -> Dict:
        """Get messages from a room."""
        room_id = request.get("room_id")
        limit = request.get("limit", 50)
        
        if not room_id:
            return {"error": "room_id required"}
        
        messages = self.messages.get(room_id, [])[-limit:]
        return {"messages": messages}
    
    async def list_rooms(self, request: Dict) -> Dict:
        """List available rooms."""
        return {
            "rooms": [
                {
                    "id": room_id,
                    "user_count": len(users),
                    "users": list(users)
                }
                for room_id, users in self.rooms.items()
            ]
        }
    
    async def broadcast(self, room_id: str, data: Dict):
        """Broadcast message to room."""
        # In a real implementation, this would use the broker
        micro.logger.info(f"Broadcasting to room {room_id}: {data}")


class ChatClient:
    """Chat client implementation."""
    
    def __init__(self, user_id: str):
        """Initialize chat client."""
        self.user_id = user_id
    
    async def join_room(self, room_id: str) -> Dict:
        """Join a room."""
        # In a real implementation, this would call the service
        return {"success": True, "room_id": room_id, "users": [self.user_id]}
    
    async def leave_room(self, room_id: str) -> Dict:
        """Leave a room."""
        return {"success": True}
    
    async def send_message(self, room_id: str, message: str) -> Dict:
        """Send a message."""
        return {"success": True, "message_id": f"{self.user_id}_{datetime.utcnow().timestamp()}"}
    
    async def get_messages(self, room_id: str, limit: int = 50) -> Dict:
        """Get messages."""
        return {"messages": []}
    
    async def list_rooms(self) -> Dict:
        """List rooms."""
        return {"rooms": []}


async def main():
    """Run chat service example."""
    # Start chat service
    service = ChatService()
    await service.init()
    
    # Start service in background
    asyncio.create_task(service.start())
    
    # Wait a bit for service to start
    await asyncio.sleep(1)
    
    # Create clients
    alice = ChatClient("alice")
    bob = ChatClient("bob")
    
    # Alice joins room
    result = await alice.join_room("general")
    print("Alice joined:", result)
    
    # Bob joins room
    result = await bob.join_room("general")
    print("Bob joined:", result)
    
    # Alice sends message
    result = await alice.send_message("general", "Hello everyone!")
    print("Alice sent:", result)
    
    # Bob sends message
    result = await bob.send_message("general", "Hi Alice!")
    print("Bob sent:", result)
    
    # Get messages
    messages = await alice.get_messages("general")
    print("Messages:", messages)
    
    # List rooms
    rooms = await alice.list_rooms()
    print("Rooms:", rooms)
    
    # Keep service running
    try:
        await asyncio.sleep(5)  # Run for 5 seconds
        print("Example completed")
    except KeyboardInterrupt:
        print("\nShutting down...")
        await service.stop()


if __name__ == "__main__":
    asyncio.run(main())
