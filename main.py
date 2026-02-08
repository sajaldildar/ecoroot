import os
import sys
import tkinter as tk
from PIL import Image, ImageTk

root = tk.Tk()

# Load image from the same directory as this script
BASE_DIR = os.path.dirname(__file__)
img_path = os.path.join(BASE_DIR, "tree_image.png.jpg")

if not os.path.exists(img_path):
	print(f"Error: image not found at {img_path}")
	sys.exit(1)

try:
	img = Image.open(img_path)
except Exception as e:
	print(f"Error opening image: {e}")
	sys.exit(1)

# Optionally resize to fit the window
try:
	img = img.resize((300, 300), Image.ANTIALIAS)
except Exception:
	pass

photo = ImageTk.PhotoImage(img)

label = tk.Label(root, image=photo)
label.pack()

root.mainloop()
