"""RPC events handling for py-micro server."""

import asyncio
from typing import Dict, List, Optional, Any
from ..broker.broker import Event as BrokerEvent, Message, Subscriber as BrokerSubscriber
from ..codec.bytes import raw
from ..logger import logger as log
from ..metadata import metadata
from ..transport.headers import headers
from .rpc_router import Router, rpcRouter
from .rpc_codec import rpcMessage
from .options import Options
from .subscriber import Subscriber


class rpcServer:
    """RPC Server implementation."""
    
    def __init__(self):
        self.opts: Optional[Options] = None
        self.router: Optional[Router] = None
        self.subscribers: Dict[Subscriber, List[BrokerSubscriber]] = {}
    
    async def HandleEvent(self, e: BrokerEvent) -> Optional[Exception]:
        """HandleEvent handles inbound messages to the service directly.
        
        These events are a result of registering to the topic with the service name.
        TODO: handle requests from an event. We won't send a response.
        
        Args:
            e: The broker event to handle
            
        Returns:
            Optional[Exception]: Error if handling failed, None otherwise
        """
        try:
            # formatting horrible cruft
            msg = e.message
            
            if msg.headers is None:
                msg.headers = {}
            
            content_type = msg.headers.get("Content-Type")
            if not content_type:
                msg.headers["Content-Type"] = "application/json"  # DefaultContentType
                content_type = "application/json"
            
            cf, err = self.newCodec(content_type)
            if err:
                return err
            
            header = dict(msg.headers)
            
            # create context
            ctx = metadata.NewContext({}, header)
            
            # TODO: inspect message header for Micro-Service & Micro-Topic
            rpc_msg = rpcMessage(
                topic=msg.headers.get(headers.Message, ""),
                contentType=content_type,
                payload=raw.Frame(data=msg.body),
                codec=cf,
                header=msg.headers,
                body=msg.body
            )
            
            # if the router is present then execute it
            r = self.router
            if self.opts and self.opts.Router:
                # create a wrapped function
                handler = self.opts.Router.ProcessMessage
                
                # execute the wrapper for it
                if self.opts.SubWrappers:
                    for wrapper in reversed(self.opts.SubWrappers):
                        handler = wrapper(handler)
                
                # set the router
                r = rpcRouter(m=handler)
            
            if r:
                return await r.ProcessMessage(ctx, rpc_msg)
            
            return None
            
        except Exception as ex:
            return ex
    
    def newCodec(self, content_type: str):
        """Create a new codec for the given content type.
        
        Args:
            content_type: The content type to create codec for
            
        Returns:
            Tuple of (codec, error)
        """
        # This should be implemented based on the codec registry
        # For now, return a placeholder
        return None, None
    
    def NewSubscriber(self, topic: str, handler: Any, opts: List[Any] = None) -> Subscriber:
        """NewSubscriber creates a new subscriber.
        
        Args:
            topic: The topic to subscribe to
            handler: The handler function
            opts: Optional subscriber options
            
        Returns:
            Subscriber: The created subscriber
        """
        # Implementation should create a new subscriber
        # This is a placeholder implementation
        return Subscriber(topic=topic, handler=handler, opts=opts or [])
    
    async def Subscribe(self, sb: Subscriber) -> Optional[Exception]:
        """Subscribe registers a subscriber.
        
        Args:
            sb: The subscriber to register
            
        Returns:
            Optional[Exception]: Error if subscription failed, None otherwise
        """
        try:
            if not self.opts or not self.opts.Broker:
                return Exception("broker not configured")
            
            opts = []
            if sb.Options().get("Queue"):
                # opts.append(broker.Queue(sb.Options()["Queue"]))
                pass
            
            if sb.Options().get("Context"):
                # opts.append(broker.SubscribeContext(sb.Options()["Context"]))
                pass
            
            if not sb.Options().get("AutoAck", True):
                # opts.append(broker.DisableAutoAck())
                pass
            
            log.info(f"Subscribing to topic: {sb.Topic()}")
            
            # This should call the actual broker subscribe method
            # sub, err = self.opts.Broker.Subscribe(sb.Topic(), self.HandleEvent, *opts)
            # For now, this is a placeholder
            sub = None
            err = None
            
            if err:
                log.warn(f"Unable to subscribe to topic: {sb.Topic()}, error: {err}")
                return err
            
            if self.router:
                err = await self.router.Subscribe(sb)
                if err:
                    log.warn(f"Unable to subscribe to topic: {sb.Topic()}, error: {err}")
                    if sub:
                        await sub.unsubscribe()
                    return err
            
            self.subscribers[sb] = [sub] if sub else []
            return None
            
        except Exception as ex:
            return ex
    
    def subscribeServer(self, config: Options):
        """subscribeServer subscribes the server to the broker.
        
        Args:
            config: Server configuration options
        """
        # Implementation should handle server subscription
        pass
    
    def reSubscribe(self, config: Options):
        """reSubscribe iterates over subscribers and re-subscribes them.
        
        Args:
            config: Server configuration options
        """
        for sb in self.subscribers:
            if self.subscribers[sb]:
                continue
            
            opts = []
            if sb.Options().get("Queue"):
                # opts.append(broker.Queue(sb.Options()["Queue"]))
                pass
            
            if sb.Options().get("Context"):
                # opts.append(broker.SubscribeContext(sb.Options()["Context"]))
                pass
            
            if not sb.Options().get("AutoAck", True):
                # opts.append(broker.DisableAutoAck())
                pass
            
            config.Logger.info(f"Subscribing to topic: {sb.Topic()}")
            
            # This should call the actual broker subscribe method
            # sub, err = config.Broker.Subscribe(sb.Topic(), self.HandleEvent, *opts)
            # For now, this is a placeholder
            sub = None
            err = None
            
            if err:
                config.Logger.warn(f"Unable to subscribe to topic: {sb.Topic()}, error: {err}")
                continue
            
            if self.router:
                try:
                    # err = await self.router.Subscribe(sb)
                    err = None  # Placeholder
                    if err:
                        config.Logger.warn(f"Unable to subscribe to topic: {sb.Topic()}, error: {err}")
                        if sub:
                            # await sub.unsubscribe()
                            pass
                        continue
                except Exception as ex:
                    config.Logger.warn(f"Unable to subscribe to topic: {sb.Topic()}, error: {ex}")
                    continue
            
            self.subscribers[sb] = [sub] if sub else []