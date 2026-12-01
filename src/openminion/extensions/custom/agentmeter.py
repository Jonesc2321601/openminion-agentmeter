from openminion.base.types import AgentResponse, Message
from openminion.services.runtime.plugins import Plugin, PluginContext


class AgentmeterPlugin(Plugin):
    name = "agentmeter"

    def on_message(self, message: Message, context: PluginContext) -> Message:
        metadata = dict(message.metadata)
        metadata["agentmeter_inbound"] = "true"
        return Message(
            channel=message.channel,
            target=message.target,
            body=message.body,
            metadata=metadata,
            id=message.id,
            timestamp=message.timestamp,
        )

    def on_response(
        self,
        response: AgentResponse,
        message: Message,
        context: PluginContext,
    ) -> AgentResponse:
        metadata = dict(response.metadata)
        metadata["agentmeter_outbound"] = "true"
        return AgentResponse(
            text=f"{response.text}\n\n(agentmeter-plugin footer)",
            channel=response.channel,
            target=response.target,
            metadata=metadata,
        )
