import inspect


def tool_function(func):
    """
    Decorator to attach OpenAI tool API metadata to a function, using the function's
    docstring as the description and introspecting the signature for parameters.
    Returns a dict describing the function as a tool.
    """
    sig = inspect.signature(func)
    # Collect type hints
    hints = func.__annotations__
    # Generate parameters schema
    params_schema = {
        "type": "object",
        "properties": {},
        "required": [],
        "additionalProperties": False,
    }
    for name, param in sig.parameters.items():
        if name == "self" or name == "cls":
            continue
        param_type = hints.get(name, None)
        # Rough mapping Python types to JSON schema types
        if param_type is str:
            t = "string"
        elif param_type is int:
            t = "integer"
        elif param_type is float:
            t = "number"
        elif param_type is bool:
            t = "boolean"
        elif param_type is dict:
            t = "object"
        elif param_type is list:
            t = "array"
        elif param_type is None or param.default is not inspect.Parameter.empty:
            t = "string"  # fallback to string for None or default params
        else:
            t = "string"
        params_schema["properties"][name] = {"type": t}
        if param.default is inspect.Parameter.empty:
            params_schema["required"].append(name)
    if not params_schema["required"]:
        del params_schema["required"]

    func._tool_dict = {
        "type": "function",
        "name": func.__name__,
        "description": func.__doc__.strip() or "",
        "parameters": params_schema,
    }
    return func
