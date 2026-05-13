# --- Imports ---
from kiteconnect import KiteConnect, KiteTicker
import logging

# --- Setup ---
logging.basicConfig(level=logging.INFO)

# --- Credentials & Initialization ---
# IMPORTANT: Replace these with your actual api_key and access_token.
# You get the access_token after a successful login via the Kite Connect API.
api_key = "hsnlxp8udalf8yeg"
access_token = "FeXInYbMz614UDYDiPXFN0r9aof1lpPe"


# 1. Initialize KiteConnect for placing orders
kite = KiteConnect(api_key=api_key)
kite.set_access_token(access_token)
logging.info("KiteConnect (for orders) initialized.")

# 2. Initialize KiteTicker for live data
kws = KiteTicker(api_key, access_token)
logging.info("KiteTicker (for data) initialized.")

# --- Strategy & State Variables ---
ltp_history = []
SMA_PERIOD = 10 
instrument_token = 738561      # Example: RELIANCE
trading_symbol = 'RELIANCE'
current_position = None       # Can be 'LONG' or None

# --- Order Placement Function ---
def place_market_order(symbol, transaction_type, quantity=1):
    """Places a market order and logs the response."""
    try:
        order_id = kite.place_order(
            variety=kite.VARIETY_REGULAR,
            exchange=kite.EXCHANGE_NSE,
            tradingsymbol=symbol,
            transaction_type=transaction_type, # Can be kite.TRANSACTION_TYPE_BUY or kite.TRANSACTION_TYPE_SELL
            quantity=quantity,
            product=kite.PRODUCT_MIS,         # Margin Intraday Squareoff
            order_type=kite.ORDER_TYPE_MARKET,
            validity=kite.VALIDITY_DAY
        )
        logging.warning(f"ORDER PLACED: {transaction_type} {quantity} {symbol} | Order ID: {order_id}")
        return order_id
    except Exception as e:
        logging.error(f"Order placement failed for {symbol}: {e}")
        return None

# --- Callback Functions ---
def on_ticks(ws, ticks):
    global current_position
    
    for tick in ticks:
        last_price = tick['last_price']
        ltp_history.append(last_price)
        
        if len(ltp_history) > SMA_PERIOD:
            ltp_history.pop(0)

        if len(ltp_history) == SMA_PERIOD:
            sma = sum(ltp_history) / SMA_PERIOD
            
            # --- STRATEGY & EXECUTION LOGIC ---
            
            # BUY Logic: If price crosses above SMA and we have no position
            if last_price > sma and current_position is None:
                logging.warning(f"BUY SIGNAL: LTP {last_price:.2f} > SMA {sma:.2f}")
                if place_market_order(trading_symbol, kite.TRANSACTION_TYPE_BUY):
                    current_position = 'LONG'

            # SELL Logic: If price crosses below SMA and we are in a long position
            if last_price < sma and current_position == 'LONG':
                logging.warning(f"SELL SIGNAL: LTP {last_price:.2f} < SMA {sma:.2f}")
                if place_market_order(trading_symbol, kite.TRANSACTION_TYPE_SELL):
                    current_position = None

            logging.info(f"LTP: {last_price:.2f} | SMA({SMA_PERIOD}): {sma:.2f} | Position: {current_position}")

def on_connect(ws, response):
    logging.info("WebSocket Connected! Subscribing to instrument token.")
    ws.subscribe([instrument_token])
    ws.set_mode(ws.MODE_LTP, [instrument_token])
    
def on_order_update(ws, order):
    """This is the most important function.
    It's called whenever there is an update to any of your orders."""
    logging.info("--- ORDER UPDATE RECEIVED ---")
    # The 'order' object is a dictionary containing all the order details.
    print(f"Order ID: {order.get('order_id')}")
    print(f"Tradingsymbol: {order.get('tradingsymbol')}")
    print(f"Status: {order.get('status')}")
    print(f"Filled Quantity: {order.get('filled_quantity')}")
    print(f"Average Price: {order.get('average_price')}")
    print(f"Order Timestamp: {order.get('order_timestamp')}")
    print("-" * 30)

def on_close(ws, code, reason):
    logging.error(f"WebSocket connection closed: {code} - {reason}")
    ws.stop()

# --- Assign Callbacks and Connect ---
kws.on_ticks = on_ticks
kws.on_connect = on_connect
kws.on_close = on_close
kws.on_order_update = on_order_update

print("Connecting to WebSocket... (This will run indefinitely. Interrupt the kernel to stop.)")
print("---REMINDER: THIS SCRIPT WILL PLACE LIVE TRADES---")
kws.connect()