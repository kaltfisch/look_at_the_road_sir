from freewili import FreeWili

fw = FreeWili.find_first().expect("Failed to find FreeWili")

# gui = fw.gui()

# gui.clear()
# gui.draw_text(10, 10, "Hello FreeWili!", size=24, color="white")
# gui.draw_image(0, 0, "~/Downloads/output.fwi")
# gui.update()

with fw:
    print("Connected to FreeWili")

    fw.set_board_leds(0, 0, 0, 0)

    fw = FreeWili.find_first().expect("No FreeWili found")
    
    # Upload your image to the device
    # fw.send_file("output.fwi", "~/Downloads/output.fwi").expect("Upload failed")

    # Display it
    # fw.show_gui_image("~/Downloads/output.fwi").expect("Failed to show image")