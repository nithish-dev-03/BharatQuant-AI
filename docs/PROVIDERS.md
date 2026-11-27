# External Provider Integration Guide

## 1. TrueData Market Data (Delayed Historical / REST)

- **Adapter location**: `backend/app/market_data/truedata/`
- **Interface**: `MarketDataProvider` (`backend/app/market_data/base.py`)
- **Development Default**: `MARKET_DATA_PROVIDER=mock` uses deterministic, NSE/BSE calendar-aligned mock candles.

### Required External Configuration
Before switching `MARKET_DATA_PROVIDER=truedata`, obtain an active TrueData subscription supporting delayed/historical NSE & BSE data and verify your plan's exact REST base URL and endpoint format:
```env
MARKET_DATA_PROVIDER=truedata
MARKET_DATA_DELAY_MINUTES=15
TRUEDATA_USERNAME=your_username
TRUEDATA_PASSWORD=your_password
TRUEDATA_AUTH_URL=https://auth.truedata.in/token
TRUEDATA_REST_BASE_URL=https://history.truedata.in
```
> **Note**: Verify exact historical query parameters (`getbars`, `symbol`, `from`, `to`, `interval`, `response=json`) and field names in `backend/app/market_data/truedata/client.py` and `mapper.py` against your active TrueData API documentation before enabling in production.

---

## 2. MSG91 SMS Notifications (India DLT Compliant)

- **Adapter location**: `backend/app/notifications/providers/msg91.py`
- **API Endpoint**: `https://control.msg91.com/api/v5/flow/`
- **Safety Default**: `SMS_ENABLED=false`, `SMS_PROVIDER=mock`

### Required External Prerequisites (India TRAI DLT)
1. Register your Principal Entity on a TRAI DLT portal (e.g., Airtel, Jio, Vodafone Idea, BSNL).
2. Register and get approval for a 6-character alphanumeric **Sender ID**.
3. Register the alert SMS template with `{#var#}` placeholders matching `backend/app/notifications/templates/alert_templates.py` (`VAR1`..`VAR6`).
4. Create a Flow in the MSG91 dashboard linking your DLT Template ID and obtain the MSG91 Flow `template_id` and `authkey`.
5. Configure `.env`:
```env
SMS_PROVIDER=msg91
SMS_ENABLED=true
SMS_RECIPIENT=91XXXXXXXXXX
MSG91_AUTH_KEY=your_msg91_authkey
MSG91_SENDER_ID=ABCDEF
MSG91_DLT_TEMPLATE_ID=your_flow_id
```

---

## 3. Google TimesFM 2.5

- **Model**: `google/timesfm-2.5-200m-pytorch` (`timesfm.TimesFM_2p5_200M_torch`)
- **License**: Apache-2.0 (code and 2.5 weights).
- **Future Upgrade Note**: TimesFM 3.0 (`google/timesfm-3.0-pytorch`) is documented as a potential future upgrade, subject to its `timesfm-non-commercial-license-v1.0` terms for self-hosted weights. V1 remains pinned to TimesFM 2.5.
