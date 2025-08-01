from typing import Any, Dict, Optional

from py_micro.client.client import Client, Options, Stream
from py_micro.client.request import RpcRequest


class HttpClient(Client):
    def __init__(self, opts: Optional[Options] = None) -> None:
        self.opts = opts if opts else Options()

    def init(self, *opts: Any) -> None:
        for o in opts:
            o(self.opts)

    def options(self) -> Options:
        return self.opts

    def new_message(self, topic: str, msg: Any, *opts: Any) -> Any:
        raise NotImplementedError

    def new_request(self, service: str, endpoint: str, req: Any, *opts: Any) -> Any:
        return RpcRequest(
            service=service,
            endpoint=endpoint,
            body=req,
        )

    async def call(
        self, ctx: Any, req: Any, rsp: Any, *opts: Any
    ) -> Optional[Exception]:
        raise NotImplementedError

    async def stream(
        self, ctx: Any, req: Any, *opts: Any
    ) -> Stream:
        raise NotImplementedError

    async def publish(
        self, ctx: Any, msg: Any, *opts: Any
    ) -> Optional[Exception]:
        raise NotImplementedError

    def __str__(self) -> str:
        return "http"


def create_http_client(**kwargs: Any) -> Client:
    return HttpClient(Options(**kwargs))