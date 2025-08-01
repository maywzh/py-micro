"""RPC Client for py-micro."""

import asyncio
import contextvars
import uuid
from typing import Any, Callable, Optional

from .client import (
    CallOption,
    Client,
    Message,
    MessageOption,
    Option,
    PublishOption,
    Request,
    RequestOption,
    Stream,
)
from .options import new_options, Options
from py_micro.broker import Broker
from py_micro.codec import Codec, CodecFactory, DefaultCodecs
from py_micro.errors import InternalServerError
from py_micro.registry import Registry, Service
from py_micro.selector import Selector
from py_micro.transport import Transport
from py_micro.client.pool import Pool, new_pool


class RpcClient(Client):
    """RpcClient implements the Client interface."""

    def __init__(self, *opts: Option):
        self.opts = new_options(*opts)
        self.pool = new_pool(
            size=self.opts.pool_size,
            ttl=self.opts.pool_ttl.total_seconds(),
            transport=self.opts.transport,
            close_timeout=self.opts.pool_close_timeout.total_seconds()
        )
        self.seq = 0
        self.once = False

        # c = self
        # for wrapper in reversed(self.opts.wrappers):
        #     c = wrapper(c)
        # self._wrapped = c

    async def init(self, *opts: Option) -> None:
        for o in opts:
            o(self.opts)

    def options(self) -> Options:
        return self.opts

    def new_message(self, topic: str, msg: Any, *opts: MessageOption) -> Message:
        return self.opts.new_message(topic, msg, *opts)

    def new_request(
        self, service: str, endpoint: str, req: Any, *opts: RequestOption
    ) -> Request:
        return self.opts.new_request(service, endpoint, req, *opts)

    async def call(
        self, ctx: contextvars.Context, req: Request, rsp: Any, *opts: CallOption
    ) -> Optional[Exception]:
        call_opts = self.opts.call_options.copy()
        for o in opts:
            o(call_opts)

        next_node = self.opts.selector.select(req.service())
        node = next(next_node)

        # TODO: implement retry logic
        err = await self.__call(ctx, node, req, rsp, call_opts)

        if err:
            self.opts.selector.mark(req.service(), node, err)

        return err

    async def stream(
        self, ctx: contextvars.Context, req: Request, *opts: CallOption
    ) -> Stream:
        call_opts = self.opts.call_options.copy()
        for o in opts:
            o(call_opts)

        node = next(self.opts.selector.select(req.service()))

        client = await self.pool.get(node.address)

        codec, err = self.new_codec(req.content_type())
        if err:
            await self.pool.release(client, err)
            raise err

        return self.opts.new_stream(req, client, codec)

    async def publish(
        self, ctx: contextvars.Context, msg: Message, *opts: PublishOption
    ) -> Optional[Exception]:
        pub_opts = self.opts.publish_options.copy()
        for o in opts:
            o(pub_opts)

        md = {}
        if msg.header():
            md = msg.header().copy()

        md["Content-Type"] = msg.content_type()
        md["Micro-Topic"] = msg.topic()

        body = self.opts.codec.encode(msg.body())

        broker_msg = self.opts.broker.new_message(
            topic=msg.topic(),
            body=body,
            header=md,
        )

        await self.opts.broker.connect()
        try:
            return await self.opts.broker.publish(broker_msg)
        finally:
            await self.opts.broker.disconnect()

    async def __call(
        self, ctx: contextvars.Context, node: Service, req: Request, rsp: Any, opts: dict
    ) -> Optional[Exception]:
        msg = self.opts.transport.new_message()
        msg.header["Content-Type"] = req.content_type()
        msg.header["Micro-Service"] = req.service()
        msg.header["Micro-Endpoint"] = req.endpoint()
        msg.header["Timeout"] = str(opts["connection_timeout"])

        codec, err = self.new_codec(req.content_type())
        if err:
            return err

        client = await self.pool.get(node.address)

        stream = self.opts.new_stream(req, client, codec)

        async def close_stream(err: Optional[Exception] = None):
            if err:
                await stream.close(err)
            else:
                await stream.close()
            await self.pool.release(client, err)

        ch = asyncio.Queue()

        async def wait_for_response():
            try:
                await stream.recv(rsp)
                ch.put_nowait(None)
            except Exception as e:
                ch.put_nowait(e)

        asyncio.create_task(wait_for_response())

        try:
            await stream.send(req.body())
        except Exception as e:
            await close_stream(e)
            return e

        try:
            err = await asyncio.wait_for(ch.get(), timeout=opts["connection_timeout"])
            await close_stream(err)
            return err
        except asyncio.TimeoutError:
            err = InternalServerError("go.micro.client", "request timeout")
            await close_stream(err)
            return err

    def new_codec(self, content_type: str) -> tuple[Optional[Codec], Optional[Exception]]:
        if content_type in self.opts.codecs:
            return self.opts.codecs[content_type], None
        if content_type in DefaultCodecs:
            return DefaultCodecs[content_type](), None
        return None, InternalServerError(
            "go.micro.client", f"unsupported Content-Type: {content_type}"
        )

    def __str__(self) -> str:
        return "rpc"


def new_rpc_client(*opts: Option) -> Client:
    """Creates a new RPC client."""
    return RpcClient(*opts)