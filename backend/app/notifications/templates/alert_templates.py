def format_signal_sms(
    symbol: str,
    signal: str,
    timeframe: str,
    rsi: float | None,
    trend: str,
    forecast_direction: str | None,
) -> tuple[str, dict[str, str]]:
    """Build concise, DLT-compatible SMS alert body and variable payload."""
    signal_label = signal.replace("_", " ")
    rsi_str = f"{rsi:.1f}" if rsi is not None else "N/A"
    trend_str = trend.title()
    fc_str = (
        "Upward estimate"
        if forecast_direction == "UPWARD"
        else ("Downward estimate" if forecast_direction == "DOWNWARD" else "Neutral estimate")
    )

    body = (
        f"MARKET ASSISTANT\n"
        f"{symbol} - {signal_label}\n"
        f"Timeframe: {timeframe}\n"
        f"RSI: {rsi_str}\n"
        f"Trend: {trend_str}\n"
        f"Forecast: {fc_str}\n"
        f"Data: Delayed\n\n"
        f"Review the application for detailed analysis."
    )
    variables = {
        "VAR1": symbol,
        "VAR2": signal_label,
        "VAR3": timeframe,
        "VAR4": rsi_str,
        "VAR5": trend_str,
        "VAR6": fc_str,
    }
    return body, variables
