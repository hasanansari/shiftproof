"""Inspect's mock model with replies written in advance. It needs the eval extra."""

from collections.abc import Mapping, Sequence

from inspect_ai.log import EvalLog, EvalSample
from inspect_ai.model import ChatMessage, Model, ModelOutput, ModelUsage, get_model

# The replies to each case, by its id.
Script = Mapping[str, Sequence[str]]


def reading_from(script: Script, id_of_text: Mapping[str, str]) -> Model:
    """Gives the next reply for the case, with more input tokens for each attempt."""

    def reply(messages: list[ChatMessage], *_: object) -> ModelOutput:
        case_id = id_of_text[messages[0].text]
        number = sum(message.role == "assistant" for message in messages)
        output = ModelOutput.from_content("scripted", script[case_id][number])
        output.usage = ModelUsage(input_tokens=1000 * (number + 1), output_tokens=50)
        return output

    model: Model = get_model("mockllm/model", custom_outputs=reply)
    return model


def only_sample(log: EvalLog) -> EvalSample:
    assert log.samples
    (sample,) = log.samples
    return sample
