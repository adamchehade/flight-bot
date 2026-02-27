import requests
import os
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes

# === CONFIG ===
BOT_TOKEN = os.environ.get("BOT_TOKEN", "8695939450:AAHMHNQcmGL6LRHzB33kDuyyzzXjieIwZCM")
CHAT_ID = os.environ.get("CHAT_ID", "7277522308")
AMADEUS_KEY = os.environ.get("AMADEUS_KEY", "oEwAoXFitJVKXTdwhtC5QOBISP5uXJtE")
AMADEUS_SECRET = os.environ.get("AMADEUS_SECRET", "09Gj7ROlutd6toyS")

# List to store multiple searches
searches = []

# Airline mapping
airlines_mapping = {
    "AF": "Air France",
    "MEA": "Middle East Airlines",
    "LX": "Swiss International Air Lines",
    "LH": "Lufthansa",
    "BA": "British Airways",
    "TK": "Turkish Airlines",
    "EK": "Emirates",
    "QR": "Qatar Airways",
    "WY": "Oman Air",
    "PC": "Pegasus Airlines",
    "TO": "Transavia",
    "A3": "Aegean Airlines",
    "AZ": "Alitalia",
    "KL": "KLM",
    "OS": "Austrian Airlines",
    "EY": "Etihad Airways",
    "SU": "Aeroflot",
    "FR": "Ryanair",
    "U2": "EasyJet",
    # add more as needed
}

# === BOT COMMANDS ===
async def new(update: Update, context: ContextTypes.DEFAULT_TYPE):
    args = context.args
    if len(args) < 6:
        await update.message.reply_text(
            "Usage:\n/new round FROM TO DEPART RETURN BUDGET\nExample:\n/new round CDG BEY 2026-04-04 2026-04-25 500"
        )
        return

    search_data = {
        "type": args[0].lower(),
        "from": args[1].upper(),
        "to": args[2].upper(),
        "depart": args[3],
        "return": args[4],
        "budget": int(args[5])
    }
    searches.append(search_data)
    await update.message.reply_text(f"✅ New search added: {search_data['from']} → {search_data['to']}")

async def stop(update: Update, context: ContextTypes.DEFAULT_TYPE):
    searches.clear()
    await update.message.reply_text("🛑 All flight searches stopped.")

async def status(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if searches:
        message = "🔎 Active searches:\n"
        for s in searches:
            message += f"{s['from']} → {s['to']}, Depart: {s['depart']}, Return: {s['return']}, Budget: {s['budget']}€\n"
        await update.message.reply_text(message)
    else:
        await update.message.reply_text("❌ No active searches.")

# === FLIGHT CHECK FUNCTION ===
async def check(context: ContextTypes.DEFAULT_TYPE):
    if not searches:
        return
    try:
        # Get Amadeus token
        auth_url = "https://test.api.amadeus.com/v1/security/oauth2/token"
        auth_data = {
            "grant_type": "client_credentials",
            "client_id": AMADEUS_KEY,
            "client_secret": AMADEUS_SECRET
        }
        auth_response = requests.post(auth_url, data=auth_data).json()
        token = auth_response.get("access_token")
        if not token:
            print("Error getting Amadeus token:", auth_response)
            return

        headers = {"Authorization": f"Bearer {token}"}

        for search_data in searches:
            params = {
                "originLocationCode": search_data["from"],
                "destinationLocationCode": search_data["to"],
                "departureDate": search_data["depart"],
                "adults": 1,
                "max": 5  # get multiple offers to find max price and airlines
            }
            if search_data["type"] == "round":
                params["returnDate"] = search_data["return"]

            response = requests.get(
                "https://test.api.amadeus.com/v2/shopping/flight-offers",
                headers=headers,
                params=params
            ).json()

            if "data" not in response or not response["data"]:
                print(f"No flights found for {search_data['from']} → {search_data['to']}")
                continue

            # Track max price and all airlines
            max_price = 0
            airlines_set = set()
            found_under_budget = False

            for offer in response["data"]:
                price = int(float(offer["price"]["total"]))
                if price > max_price:
                    max_price = price

                for itinerary in offer["itineraries"]:
                    for segment in itinerary["segments"]:
                        code = segment["carrierCode"]
                        airlines_set.add(airlines_mapping.get(code, code))

                if price <= search_data["budget"]:
                    found_under_budget = True

            # Log to console
            print(f"Checked {search_data['from']} → {search_data['to']}: Max price={max_price}, Airlines={', '.join(airlines_set)}")

            # Notify via Telegram if any offer is under budget
            if found_under_budget:
                message = f"""
🔥 Flight Found!

{search_data['from']} → {search_data['to']}
Depart: {search_data['depart']}
Return: {search_data['return']}
Airlines: {', '.join(airlines_set)}
Max Price: {max_price}€
"""
                bot = context.bot
                await bot.send_message(chat_id=CHAT_ID, text=message)

    except Exception as e:
        print("Error in check:", e)

# === BOT SETUP ===
app = ApplicationBuilder().token(BOT_TOKEN).build()
app.add_handler(CommandHandler("new", new))
app.add_handler(CommandHandler("stop", stop))
app.add_handler(CommandHandler("status", status))

# Run the check every 60 seconds for testing
app.job_queue.run_repeating(check, interval=86400, first=5)

app.run_polling()