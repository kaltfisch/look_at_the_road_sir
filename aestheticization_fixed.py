from freewili import FreeWili

fw = FreeWili.find_first().expect("Failed to find FreeWili")

def main() -> None:
    with fw:
        print("Connected to FreeWili")

        fw.set_board_leds(0, 0, 0, 0)

        try:
            if hasattr(fw, "GUIAPI") and getattr(fw, "GUIAPI"):
                fw.GUIAPI.addControlPicture(
                    117,
                    1,  # iControlIndex
                    64,  # iX
                    64,  # iY
                    "us.png",
                    1,  # iVisible
                )
            else:
                print("FreeWili has no `obGUIAPI`; skipping GUI control.")
        except Exception as e:
            print(f"GUI control failed: {e}")


if __name__ == "__main__":
    main()
