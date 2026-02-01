import tkinter as tk
from PIL import Image, ImageTk

def main():
    root = tk.Tk()
    root.title("FREE‑WILi Style Panel")

    # Load image
    img = Image.open("cookie.png")
    tk_img = ImageTk.PhotoImage(img)

    # Create a label to display the image
    label = tk.Label(root, image=tk_img)
    label.pack(padx=20, pady=20)

    root.mainloop()

if __name__ == "__main__":
    main()