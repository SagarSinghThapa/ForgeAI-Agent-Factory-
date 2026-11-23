import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

from jsonschema import validate
print("Testing jsonschema.validate...")
validate(instance={"text": "hello"}, schema={"type": "object", "properties": {"text": {"type": "string"}}})
print("jsonschema OK!")

import asyncio
print("Testing asyncio...")
async def run():
    print("Inside coroutine")
    return "done"
res = asyncio.run(run())
print("asyncio OK:", res)

from forge.tools.base import BaseTool, ToolRegistration
from forge.tools.gateway import MCPGateway, ToolRequest

class T(BaseTool):
    @property
    def registration(self):
        return ToolRegistration(name="t", description="d", input_schema={"type": "object"})
    async def execute(self, a, t):
        print("T.execute called")
        return "t_ok"

async def test_gw():
    gw = MCPGateway()
    gw.register_tool(T())
    print("Calling gw.dispatch...")
    r = await gw.dispatch(ToolRequest(tool_name="t", arguments={}, request_id="1"))
    print("gw.dispatch finished:", r)

asyncio.run(test_gw())
print("ALL OK!")
