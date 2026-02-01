from freewili import FreeWili
from freewili.framing import ResponseFrame
from freewili.types import (
    AccelData,
    EventDataType,
    EventType,
    GPIOData,
    ButtonData,
    IRData,
    BatteryData,
)


# Map logic → onboard audio filenames
AUDIO_MAP = {
    "alert_lv_one": "alert_lv_one.wav",
    "alert_lv_two": "alert_lv_two.wav",
    "alert_lv_three": "alert_lv_three.wav",
    "alert_lv_four": "alert_lv_four.wav",
    "grey_button": "grey_button.wav",
    "red_button": "red_button.wav",
}

# Audio files to play for each driver distraction level
DISTRACTION_AUDIO = [
    "alert_lv_one.wav",      # Counter = 1
    "alert_lv_two.wav",      # Counter = 2
    "alert_lv_three.wav",    # Counter = 3
    "alert_lv_four.wav",     # Counter = 4
]

# Global counter for driver looking away from road
driver_distraction_counter = 0


def play_onboard(fw: FreeWili, filename: str) -> None:
    """Play an audio file stored on the FreeWili device."""
    try:
        fw.play_audio(filename).expect(f"Failed to play {filename}")
    except Exception as e:
        print(f"Audio playback error: {e}")


def event_handler(event_type: EventType, frame: ResponseFrame, data: EventDataType) -> None:
    """Handle events from FreeWili and trigger onboard audio."""
    global driver_distraction_counter
    
    match event_type:

        case EventType.Accel:
            data: AccelData = data
            print(f"Accel Event: {data}")

        case EventType.GPIO:
            data: GPIOData = data
            print(f"GPIO Event: {data.raw}")

        case EventType.Button:
            data: ButtonData = data
            print(f"Button Event: {data}")

        case EventType.IR:
            data: IRData = data
            print(f"IR Event: {data}")
            
            # Check if this IR event indicates driver looking away from road
            # Adjust this logic based on your IR data structure
            if hasattr(data, 'direction') and data.direction == "away":
                driver_distraction_counter += 1
                print(f"Driver looking away from road! Counter: {driver_distraction_counter}")
                
                # Play appropriate audio based on counter level
                if driver_distraction_counter <= len(DISTRACTION_AUDIO):
                    audio_file = DISTRACTION_AUDIO[driver_distraction_counter - 1]
                    play_onboard(fw, audio_file)
                else:
                    # If counter exceeds available audio files, play the last one
                    play_onboard(fw, DISTRACTION_AUDIO[-1])

        case EventType.Battery:
            data: BatteryData = data
            print(f"Battery Event: {data}")

        case _:
            print(f"{event_type}: Event Data: {data}")


# --- Main Program ---

fw = FreeWili.find_first().expect("Failed to find FreeWili")

with fw:
    print(f"Connected to FreeWili {fw}")

    fw.set_event_callback(event_handler)

    print("Enabling events...")
    fw.enable_gpio_events(True).expect("Failed to enable GPIO events")
    fw.enable_accel_events(True, 33).expect("Failed to enable accel events")
    fw.enable_button_events(True, 33).expect("Failed to enable button events")
    fw.enable_ir_events(True).expect("Failed to enable IR events")
    fw.enable_battery_events(True).expect("Failed to enable battery events")

    print("Listening for events...")
    print(f"Driver distraction counter: {driver_distraction_counter}")
    try:
        while True:
            fw.process_events()
    except KeyboardInterrupt:
        print("Stopping event loop...")
        print(f"Final driver distraction counter: {driver_distraction_counter}")

    print("Disabling events...")
    fw.enable_gpio_events(False)
    fw.enable_accel_events(False)
    fw.enable_button_events(False)
    fw.enable_ir_events(False)
    fw.enable_battery_events(False)

    print("Exiting.")
