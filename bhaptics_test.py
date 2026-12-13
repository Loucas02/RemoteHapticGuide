
import asyncio
import os
from pathlib import Path

import bhaptics_python
from dotenv import load_dotenv

# ==========================
# LOAD CREDENTIALS
# ==========================

load_dotenv(Path(__file__).parent / ".env")

APP_ID = os.getenv("BHAPTICS_APP_ID")
API_KEY = os.getenv("BHAPTICS_API_KEY")

# ==========================
# HAPTIC EVENTS
# ==========================

EVENTS = {
    "1": "navigate_left",
    "2": "navigate_right",
    "3": "navigate_stop",
    "4": "navigate_forward"
}

# ==========================
# MAIN
# ==========================

async def main():

    print("=" * 45)
    print("REMOTE HAPTIC GUIDE - BHAPTICS TEST")
    print("=" * 45)

    if not APP_ID or not API_KEY:

        print("ERROR: Missing App ID or API Key.")
        print("Check your .env file.")
        return

    print("Credentials loaded successfully.")
    print("Initializing bHaptics SDK...")

    result = await bhaptics_python.registry_and_initialize(
        APP_ID,
        API_KEY,
        ""
    )

    print(f"Initialization result: {result}")

    if not result:

        print("ERROR: SDK initialization failed.")
        return

    try:

        print("bHaptics SDK initialized successfully!")

        while True:

            print("\n--- HAPTIC TEST MENU ---")
            print("1 - LEFT")
            print("2 - RIGHT")
            print("3 - STOP")
            print("4 - FORWARD")
            print("5 - Stop all vibrations")
            print("Q - Exit")

            choice = (
                await asyncio.to_thread(input, "Select: ")
            ).strip().lower()

            if choice == "q":
                break

            elif choice == "5":

                await bhaptics_python.stop_all()
                print("All vibrations stopped.")

            elif choice in EVENTS:

                event = EVENTS[choice]

                await bhaptics_python.stop_all()

                request_id = await bhaptics_python.play_event(
                    event
                )

                print(f"Event: {event}")
                print(f"Request ID: {request_id}")

                await asyncio.sleep(0.8)

            else:

                print("Invalid option.")

    finally:

        await bhaptics_python.stop_all()
        await bhaptics_python.close()

        print("bHaptics SDK connection closed.")


if __name__ == "__main__":
    asyncio.run(main())
