from cooking.compiler.adapters.dispatcher import dispatch_file, dispatch_raw
from cooking.cdm.draft import RecipeDraft


def adapt(*, file_path: str = "", raw_content=None, input_type: str = "", source_ref: str = "") -> RecipeDraft:
    if file_path:
        return dispatch_file(file_path, input_type=input_type)
    return dispatch_raw(raw_content, input_type=input_type, source_ref=source_ref)
