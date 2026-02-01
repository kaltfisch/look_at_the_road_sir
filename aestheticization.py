from freewili import FreeWili

fw = FreeWili.find_first().expect("Failed to find FreeWili")

with fw:
    print("Connected to FreeWili")

    fw.set_board_leds(0, 0, 0, 0)

    fw = FreeWili.find_first().expect("No FreeWili found")