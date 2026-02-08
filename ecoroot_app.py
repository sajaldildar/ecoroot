import base64
import hashlib
import json
import os
import platform
import subprocess
import random
import tkinter as tk
try:
    from PIL import Image, ImageTk
except Exception:
    Image = None
    ImageTk = None
from collections import deque
from datetime import datetime, timedelta
from tkinter import ttk, messagebox

import matplotlib.pyplot as plt
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from tkinter import filedialog

# AI modules
try:
    from ai_module import TreeHealthAI, PlantingAI, CareSchedulerAI
except Exception:
    TreeHealthAI = None
    PlantingAI = None
    CareSchedulerAI = None

# Professional Plant Theme Colors (updated to blue palette)
BACKGROUND = "#e3f2fd"  # Light blue background
PANEL_BG = "#ffffff"  # White panels
PRIMARY = "#2196F3"  # Blue
SECONDARY = "#1976D2"  # Darker blue
ACCENT = "#FF9800"  # Orange accent
HIGHLIGHT = "#64B5F6"  # Light blue highlight
TEXT = "#333333"  # Dark text for better contrast
SECONDARY_TEXT = "#757575"  # Muted gray
BUTTON_BG = "#2196F3"  # Blue for buttons
BORDER = "#E0E0E0"  # Light gray border
INPUT_BG = "#E3F2FD"  # Light blue input background

# Path to the login image provided by the user (placed in project root)
LOGIN_IMAGE_PATH = os.path.join(os.path.dirname(__file__), "tree_image.png.jpg")

# When True, draw a procedurally generated, more realistic tree in the login side panel
LOGIN_REALISTIC_TREE = True

# Professional Dark Theme Colors (for the main app, plant-based: dark green, brown, black, maroon, beige)
DARK_BACKGROUND = "#000000"  # Black
DARK_PANEL_BG = "#1a4d1a"  # Dark green
DARK_PRIMARY = "#228B22"  # Forest green
DARK_SECONDARY = "#8B4513"  # Brown
DARK_ACCENT = "#800000"  # Maroon
DARK_HIGHLIGHT = "#F5F5DC"  # Beige
DARK_TEXT = "#F5F5DC"  # Beige
DARK_SECONDARY_TEXT = "#D2B48C"  # Tan
DARK_BUTTON_BG = "#2d5016"  # Dark green
DARK_BORDER = "#654321"  # Brown


class TreeNode:
    """Tree node for growth stage tracking"""

    def __init__(self, stage, parent=None):
        self.stage = stage
        self.parent = parent
        self.children = []
        self.timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    def add_child(self, stage):
        child = TreeNode(stage, self)
        self.children.append(child)
        return child

    def get_next_stage(self):
        """Get the next growth stage"""
        growth_stages = ["Seedling", "Sapling", "Young", "Mature", "Old Growth"]
        current_index = growth_stages.index(self.stage) if self.stage in growth_stages else -1

        if current_index < len(growth_stages) - 1:
            return growth_stages[current_index + 1]
        return self.stage

    def get_previous_stage(self):
        """Get the previous growth stage"""
        growth_stages = ["Seedling", "Sapling", "Young", "Mature", "Old Growth"]
        current_index = growth_stages.index(self.stage) if self.stage in growth_stages else -1

        if current_index > 0:
            return growth_stages[current_index - 1]
        return self.stage


class LocationGraph:
    """Graph for mapping locations with basic features"""

    def __init__(self):
        self.nodes = {}
        self.edges = {}
        self.location_groups = {}

    def add_location(self, name, group=None):
        if name not in self.nodes:
            self.nodes[name] = {
                'group': group,
                'soil_type': 'Unknown',
                'sunlight': 'Unknown',
                'planted_trees': []
            }
            self.edges[name] = []

            # Add to group if specified
            if group:
                if group not in self.location_groups:
                    self.location_groups[group] = []
                self.location_groups[group].append(name)

    def add_connection(self, loc1, loc2):
        if loc1 in self.nodes and loc2 in self.nodes:
            if loc2 not in self.edges[loc1]:
                self.edges[loc1].append(loc2)
            if loc1 not in self.edges[loc2]:
                self.edges[loc2].append(loc1)

    def remove_location(self, name):
        if name in self.nodes:
            # Remove from group
            group = self.nodes[name].get('group')
            if group and group in self.location_groups and name in self.location_groups[group]:
                self.location_groups[group].remove(name)
                if not self.location_groups[group]:
                    del self.location_groups[group]

            del self.nodes[name]
            if name in self.edges:
                del self.edges[name]
            # Remove connections to this location
            for location in list(self.edges.keys()):
                if name in self.edges[location]:
                    self.edges[location].remove(name)

    def get_locations_in_group(self, group_name):
        """Get all locations belonging to a specific group"""
        return self.location_groups.get(group_name, [])


class UpdateQueue:
    """Queue for managing history and updates"""

    def __init__(self):
        self.queue = deque()

    def enqueue(self, update):
        update['id'] = len(self.queue) + 1
        self.queue.append(update)
        if len(self.queue) > 500:  # Reduced history size
            self.queue.popleft()

    def dequeue(self):
        if self.queue:
            return self.queue.popleft()
        return None

    def get_history(self, filter_type=None, start_date=None, end_date=None):
        """Get filtered history"""
        history = list(self.queue)

        if filter_type:
            history = [item for item in history if item.get('action') == filter_type]

        if start_date:
            history = [item for item in history if
                       datetime.strptime(item['timestamp'], "%Y-%m-%d %H:%M:%S") >= start_date]

        if end_date:
            history = [item for item in history if
                       datetime.strptime(item['timestamp'], "%Y-%m-%d %H:%M:%S") <= end_date]

        return history

    def clear_history(self):
        """Clear all history"""
        self.queue.clear()


class PlanningData:
    """Class for managing tree planting planning data"""

    def __init__(self):
        self.planting_schedule = []
        self.seasonal_recommendations = {
            'Spring': ['Shisham (Dalbergia sissoo)', 'Neem Tree (Azadirachta indica)', 'Mango Tree (Mangifera indica)'],
            'Summer': ['Jamun Tree (Syzygium cumini)', 'Chir Pine (Pinus roxburghii)'],
            'Fall': ['Willow', 'Banyan (Ficus benghalensis)'],
            'Winter': ['Guava Tree (Psidium guajava)', 'Farash (Tamarix aphylla)', 'Ber (Ziziphus jujuba)']
        }

    def add_planned_planting(self, tree_id, location, species, planned_date, notes=""):
        """Add a planned planting"""
        planting = {
            'id': f"PP{len(self.planting_schedule) + 1:04d}",
            'tree_id': tree_id,
            'location': location,
            'species': species,
            'planned_date': planned_date,
            'notes': notes,
            'status': 'Planned',
            'created_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        self.planting_schedule.append(planting)
        return planting

    def get_seasonal_recommendations(self, season):
        """Get tree recommendations for a season"""
        return self.seasonal_recommendations.get(season, [])

    def get_season(self, month):
        """Get season from month"""
        if month in [12, 1, 2]:
            return "Winter"
        elif month in [3, 4, 5]:
            return "Spring"
        elif month in [6, 7, 8]:
            return "Summer"
        else:
            return "Fall"


class EcoRootApp:
    def __init__(self, root):
        self.root = root
        self.root.title("EcoRoot - Tree Management System")
        self.root.geometry("1200x800")
        self.root.configure(bg=BACKGROUND)

        # Initialize data structures
        self.location_graph = LocationGraph()
        self.update_queue = UpdateQueue()
        self.tree_data = {}
        self.measurements = {}
        self.planning_data = PlanningData()

        # AI components
        self.tree_health_ai = TreeHealthAI() if TreeHealthAI else None
        self.planting_ai = PlantingAI(self.location_graph, self.planning_data) if PlantingAI else None
        self.care_ai = CareSchedulerAI(self.tree_data) if CareSchedulerAI else None

        # Security
        self.current_user = None
        self.key = None
        self.salt = None
        self.users_file = "users.enc"
        self.init_encryption()

        # Load existing data
        self.load_data()

        # Setup styles
        self.setup_styles()

        # Create main container
        self.main_container = tk.Frame(root, bg=BACKGROUND)
        self.main_container.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # Show login screen
        self.show_login()

        # Handle window closing
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        """Handle window closing"""
        if messagebox.askokcancel("Quit", "Do you want to quit?"):
            self.save_data()
            self.root.destroy()

    # PORTION 1: User Authentication and Setup
    def init_encryption(self):
        """Initialize encryption for user data"""
        salt_file = "salt.key"

        if not os.path.exists(salt_file):
            # Generate new salt and save it
            self.salt = os.urandom(16)
            with open(salt_file, "wb") as f:
                f.write(self.salt)
        else:
            # Load existing salt
            with open(salt_file, "rb") as f:
                self.salt = f.read()

        # Derive key from fixed password
        password = b"EcoRootSecurePassword123"
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=self.salt,
            iterations=100000,
        )
        self.key = base64.urlsafe_b64encode(kdf.derive(password))

        # Check if users file exists, if not create it
        if not os.path.exists(self.users_file):
            self.save_encrypted_data({"users": {}})

    def encrypt_data(self, data):
        """Encrypt data using Fernet"""
        f = Fernet(self.key)
        return f.encrypt(json.dumps(data).encode())

    def decrypt_data(self, encrypted_data):
        """Decrypt data using Fernet"""
        f = Fernet(self.key)
        return json.loads(f.decrypt(encrypted_data).decode())

    def save_encrypted_data(self, data):
        """Save encrypted data to file"""
        # Convert bytes salt to base64 string for JSON serialization
        data_copy = data.copy()
        if "users" in data_copy:
            for username in data_copy["users"]:
                if "salt" in data_copy["users"][username]:
                    salt_bytes = data_copy["users"][username]["salt"]
                    data_copy["users"][username]["salt"] = base64.b64encode(salt_bytes).decode('utf-8')

        encrypted = self.encrypt_data(data_copy)
        with open(self.users_file, "wb") as f:
            f.write(encrypted)

    def load_encrypted_data(self):
        """Load encrypted data from file"""
        try:
            with open(self.users_file, "rb") as f:
                encrypted_data = f.read()
            data = self.decrypt_data(encrypted_data)

            # Convert base64 salt strings back to bytes
            if "users" in data:
                for username in data["users"]:
                    if "salt" in data["users"][username]:
                        salt_str = data["users"][username]["salt"]
                        data["users"][username]["salt"] = base64.b64decode(salt_str)

            return data
        except:
            return {"users": {}}

    def setup_styles(self):
        """Setup custom styles for widgets"""
        style = ttk.Style()
        style.theme_use('clam')

        # Configure styles for professional dark theme
        style.configure('Header.TLabel', font=('Arial', 20, 'bold'), background=DARK_BACKGROUND, foreground=DARK_TEXT)
        style.configure('SubHeader.TLabel', font=('Arial', 16, 'bold'), background=DARK_BACKGROUND,
                        foreground=DARK_TEXT)
        style.configure('Primary.TButton', font=('Arial', 12, 'bold'), background=DARK_PRIMARY, foreground='white')
        style.configure('Secondary.TButton', font=('Arial', 12, 'bold'), background=DARK_SECONDARY, foreground='white')
        style.configure('Accent.TButton', font=('Arial', 12, 'bold'), background=DARK_ACCENT, foreground='white')
        style.configure('Highlight.TButton', font=('Arial', 12, 'bold'), background=DARK_HIGHLIGHT, foreground='black')
        style.configure('BackButton.TButton', font=('Arial', 12, 'bold'), background=DARK_BUTTON_BG,
                        foreground=DARK_TEXT)
        style.configure('Treeview', font=('Arial', 11), background=DARK_PANEL_BG, foreground=DARK_TEXT)
        style.configure('Treeview.Heading', font=('Arial', 11, 'bold'), background=DARK_PRIMARY, foreground='white')
        style.configure('TEntry', font=('Arial', 11), fieldbackground=DARK_PANEL_BG, foreground=DARK_TEXT)
        style.configure('TCombobox', font=('Arial', 11), fieldbackground=DARK_PANEL_BG, foreground=DARK_TEXT)
        style.configure('TNotebook', background=DARK_BACKGROUND, foreground=DARK_TEXT)
        style.configure('TNotebook.Tab', background=DARK_PANEL_BG, foreground=DARK_TEXT, padding=[10, 5])
        style.map('TNotebook.Tab', background=[('selected', DARK_PRIMARY)], foreground=[('selected', DARK_TEXT)])

    def create_logo(self):
        """Create a professional plant logo with leaf imagery"""
        logo_frame = tk.Frame(self.main_container, bg=BACKGROUND)
        logo_frame.pack(side=tk.LEFT, fill=tk.Y, padx=10, pady=10)

        # Create a canvas for the logo
        canvas = tk.Canvas(logo_frame, width=200, height=200, bg=BACKGROUND, highlightthickness=0)
        canvas.pack()

        # Draw a stylized plant with leaves
        # Main stem
        canvas.create_line(100, 180, 100, 50, fill=SECONDARY, width=4)

        # Draw leaves
        # Left leaf
        canvas.create_oval(50, 80, 90, 120, fill=PRIMARY, outline="", width=0)
        canvas.create_line(100, 100, 70, 100, fill=SECONDARY, width=2)

        # Right leaf
        canvas.create_oval(110, 80, 150, 120, fill=PRIMARY, outline="", width=0)
        canvas.create_line(100, 100, 130, 100, fill=SECONDARY, width=2)

        # Top leaf
        canvas.create_oval(80, 30, 120, 70, fill=HIGHLIGHT, outline="", width=0)
        canvas.create_line(100, 100, 100, 50, fill=SECONDARY, width=2)

        # Add small details to leaves
        canvas.create_line(70, 90, 90, 90, fill=SECONDARY, width=1)
        canvas.create_line(70, 100, 90, 100, fill=SECONDARY, width=1)
        canvas.create_line(70, 110, 90, 110, fill=SECONDARY, width=1)

        canvas.create_line(110, 90, 130, 90, fill=SECONDARY, width=1)
        canvas.create_line(110, 100, 130, 100, fill=SECONDARY, width=1)
        canvas.create_line(110, 110, 130, 110, fill=SECONDARY, width=1)

        canvas.create_line(90, 40, 110, 40, fill=SECONDARY, width=1)
        canvas.create_line(90, 50, 110, 50, fill=SECONDARY, width=1)
        canvas.create_line(90, 60, 110, 60, fill=SECONDARY, width=1)

        # Add title
        tk.Label(logo_frame, text="EcoRoot", font=('Arial', 24, 'bold'),
                 bg=BACKGROUND, fg=PRIMARY).pack(pady=10)

        tk.Label(logo_frame, text="The best app for your plants", font=('Arial', 12),
                 bg=BACKGROUND, fg=SECONDARY_TEXT).pack()

        return logo_frame

    def draw_realistic_tree(self, parent, width, height):
        """Draw a more realistic tree illustration on a canvas inside `parent`."""
        canvas = tk.Canvas(parent, width=width, height=height, bg="#4CAF50", highlightthickness=0)
        canvas.pack(fill=tk.BOTH, expand=True)

        # Trunk
        trunk_w = max(24, width // 8)
        trunk_x = width // 2
        trunk_top = int(height * 0.45)
        trunk_bottom = int(height * 0.92)

        canvas.create_rectangle(trunk_x - trunk_w // 2, trunk_top, trunk_x + trunk_w // 2, trunk_bottom,
                                fill="#8B5A2B", outline="")

        # Bark texture lines
        for i in range(5):
            x = trunk_x - trunk_w // 2 + int(i * (trunk_w / 4))
            canvas.create_line(x, trunk_top + 8, x + 6, trunk_bottom - 12, fill="#6e3f1b", width=1)

        # Branches
        for b in range(6):
            sx = trunk_x
            sy = trunk_top + int(b * (trunk_bottom - trunk_top) * 0.12)
            ex = trunk_x + int(((-1) ** b) * (width * (0.18 + 0.05 * (b % 3))))
            ey = sy - int(30 + 20 * (b % 3))
            canvas.create_line(sx, sy, ex, ey, fill="#5b3a21", width=3 + (b % 3), smooth=True)

        # Leaf canopy: many overlapping ovals with slight color variations
        leaf_colors = ["#2E8B57", "#3CB371", "#228B22", "#6BBF59", "#4CAF50"]
        random.seed(42)  # stable layout between runs
        for _ in range(140):
            lx = int(random.gauss(width // 2, width * 0.12))
            ly = int(random.gauss(height * 0.32, height * 0.12))
            lw = random.randint(int(width * 0.06), int(width * 0.18))
            lh = random.randint(int(height * 0.05), int(height * 0.14))
            color = random.choice(leaf_colors)
            canvas.create_oval(lx - lw // 2, ly - lh // 2, lx + lw // 2, ly + lh // 2, fill=color, outline="")

        # Light highlights on top leaves
        for _ in range(18):
            lx = int(random.gauss(width // 2, width * 0.14))
            ly = int(random.gauss(height * 0.22, height * 0.08))
            rw = random.randint(int(width * 0.03), int(width * 0.07))
            rh = random.randint(int(height * 0.02), int(height * 0.05))
            canvas.create_oval(lx - rw // 2, ly - rh // 2, lx + rw // 2, ly + rh // 2, fill="#AEE6A1", outline="", stipple="gray50")

        # Ground shadow
        canvas.create_oval(int(width * 0.18), trunk_bottom - 6, int(width * 0.82), trunk_bottom + 28,
                           fill="#133913", outline="")

        # Tabs are initialized on the dashboard, not on the login screen.

    def setup_tabs(self):
        # Notebook for main app sections
        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)

        # Placeholder existing tabs (if any, they can be created similarly)
        # New AI Tabs
        self.setup_tree_health_tab()
        self.setup_ai_recommendations_tab()
        self.setup_care_scheduler_tab()

    def setup_tree_health_tab(self):
        tab = tk.Frame(self.notebook, bg=DARK_BACKGROUND)
        self.notebook.add(tab, text="Tree Health")

        controls = tk.Frame(tab, bg=DARK_BACKGROUND)
        controls.pack(side=tk.TOP, fill=tk.X, padx=10, pady=10)

        self.health_upload_btn = ttk.Button(controls, text="Upload Image", command=self.upload_tree_image)
        self.health_upload_btn.pack(side=tk.LEFT)
        self.health_progress = tk.Label(controls, text="", bg=DARK_BACKGROUND, fg=DARK_TEXT)
        self.health_progress.pack(side=tk.LEFT, padx=10)

        self.health_image_label = tk.Label(tab, bg=DARK_BACKGROUND)
        self.health_image_label.pack(side=tk.LEFT, padx=10, pady=10)

        self.health_result = tk.Text(tab, height=10, width=70, bg=DARK_PANEL_BG, fg=DARK_TEXT)
        self.health_result.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Right panel for probability bars
        right_panel = tk.Frame(tab, bg=DARK_BACKGROUND)
        right_panel.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=10, pady=10)
        tk.Label(right_panel, text="Top Predictions", bg=DARK_BACKGROUND, fg=DARK_TEXT, font=('Arial', 12, 'bold')).pack(anchor='w')
        self.prob_bars = []
        for _ in range(3):
            row = tk.Frame(right_panel, bg=DARK_BACKGROUND)
            row.pack(fill=tk.X, pady=4)
            lbl = tk.Label(row, text="-", width=18, anchor='w', bg=DARK_BACKGROUND, fg=DARK_TEXT)
            lbl.pack(side=tk.LEFT)
            canvas = tk.Canvas(row, height=18, bg=DARK_PANEL_BG, highlightthickness=0)
            canvas.pack(side=tk.LEFT, fill=tk.X, expand=True)
            self.prob_bars.append((lbl, canvas))

    def upload_tree_image(self):
        path = filedialog.askopenfilename(filetypes=[("Image Files", "*.jpg;*.jpeg;*.png;*.bmp")])
        if not path:
            return
        try:
            pil_img = Image.open(path)
            pil_img = pil_img.resize((300, 300))
            photo = ImageTk.PhotoImage(pil_img)
            self.health_image_label.configure(image=photo)
            self.health_image_label.image = photo
        except Exception:
            messagebox.showerror("Error", "Failed to load image.")
            return

        def run_ai():
            try:
                if not self.tree_health_ai:
                    result = {
                        "disease_type": "Unknown", "severity_score": 0,
                        "growth_impact_prediction": "Low", "advice": "AI unavailable."
                    }
                else:
                    result = self.tree_health_ai.assess_health(path)
                self.health_result.delete("1.0", tk.END)
                self.health_result.insert(
                    tk.END,
                    (
                        f"Disease: {result.get('disease_type','Unknown')}\n"
                        f"Severity: {result.get('severity_score',0)} / 100\n\n"
                        f"Advice:\n{result.get('advice','')}"
                    )
                )
                # Draw probability bars if available
                preds = result.get('top_predictions', [])
                for i, (lbl, canvas) in enumerate(self.prob_bars):
                    canvas.delete('all')
                    if i < len(preds):
                        label = preds[i].get('label', '-')
                        prob = int(preds[i].get('prob', 0))
                        lbl.config(text=label)
                        width = max(10, int(prob * 2))
                        canvas.create_rectangle(0, 0, width, 18, fill=PRIMARY, outline="")
                        canvas.create_text(width + 20, 9, text=f"{prob}%", fill=DARK_TEXT, anchor='w')
                    else:
                        lbl.config(text='-')
                # Log
                self.update_queue.enqueue({
                    "action": "tree_health_advanced",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "image": os.path.basename(path),
                    "disease_type": result.get("disease_type",""),
                    "severity_score": result.get("severity_score",0),
                    "advice": result.get("advice",""),
                })
                self.save_data()
            finally:
                self.health_upload_btn.config(state=tk.NORMAL)
                self.health_progress.config(text="")

        # Indicate processing and disable button
        self.health_upload_btn.config(state=tk.DISABLED)
        self.health_progress.config(text="Processing…")
        import threading
        threading.Thread(target=run_ai, daemon=True).start()

    def setup_ai_recommendations_tab(self):
        tab = tk.Frame(self.notebook, bg=DARK_BACKGROUND)
        self.notebook.add(tab, text="AI Recommendations")

        form = tk.Frame(tab, bg=DARK_BACKGROUND)
        form.pack(side=tk.TOP, fill=tk.X, padx=10, pady=10)

        tk.Label(form, text="Location:", bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(side=tk.LEFT)
        loc_var = tk.StringVar()
        self.rec_location_var = loc_var
        loc_ids = list(self.location_graph.nodes.keys())
        self.rec_location = ttk.Combobox(form, textvariable=loc_var, values=loc_ids, state="readonly")
        self.rec_location.pack(side=tk.LEFT, padx=8)

        tk.Label(form, text="Preferences (multi-select):", bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(side=tk.LEFT, padx=8)
        # Preferences listbox
        pref_frame = tk.Frame(tab, bg=DARK_BACKGROUND)
        pref_frame.pack(fill=tk.X, padx=10)
        self.pref_list = tk.Listbox(pref_frame, selectmode=tk.MULTIPLE, height=5, exportselection=False)
        for s in ["Neem", "Mango", "Guava", "Willow", "Jamun"]:
            self.pref_list.insert(tk.END, s)
        self.pref_list.pack(side=tk.LEFT, padx=10, pady=5)

        self.rec_progress = tk.Label(pref_frame, text="", bg=DARK_BACKGROUND, fg=DARK_TEXT)
        self.rec_progress.pack(side=tk.LEFT, padx=10)

        self.rec_btn = ttk.Button(form, text="Generate Plan", command=self.get_recommendation)
        self.rec_btn.pack(side=tk.LEFT, padx=10)

        # Results table
        table_frame = tk.Frame(tab, bg=DARK_BACKGROUND)
        table_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        self.rec_table = ttk.Treeview(table_frame, columns=("species", "score"), show="headings")
        self.rec_table.heading("species", text="Species", command=lambda: self.sort_treeview(self.rec_table, 0, False))
        self.rec_table.heading("score", text="Suitability", command=lambda: self.sort_treeview(self.rec_table, 1, True))
        self.rec_table.pack(fill=tk.BOTH, expand=True)

        info_frame = tk.Frame(tab, bg=DARK_BACKGROUND)
        info_frame.pack(fill=tk.X, padx=10, pady=(4, 10))
        self.eco_label = tk.Label(info_frame, text="Ecological Impact: -", bg=DARK_BACKGROUND, fg=DARK_TEXT)
        self.eco_label.pack(side=tk.LEFT)

        self.rec_output = tk.Text(tab, height=6, width=100, bg=DARK_PANEL_BG, fg=DARK_TEXT)
        self.rec_output.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Scenario simulation controls
        scenario = tk.Frame(tab, bg=DARK_BACKGROUND)
        scenario.pack(fill=tk.X, padx=10, pady=10)
        tk.Label(scenario, text="Scenario: compute cumulative impact for selected species", bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(anchor='w')
        self.scenario_btn = ttk.Button(scenario, text="Compute Scenario", command=self.compute_scenario)
        self.scenario_btn.pack(side=tk.LEFT, padx=6)
        self.scenario_label = tk.Label(scenario, text="", bg=DARK_BACKGROUND, fg=DARK_TEXT)
        self.scenario_label.pack(side=tk.LEFT, padx=10)

    def get_recommendation(self):
        loc_id = self.rec_location_var.get()
        prefs = [self.pref_list.get(i) for i in self.pref_list.curselection()]
        if not loc_id:
            messagebox.showwarning("Missing", "Please select a location.")
            return

        def run_ai():
            try:
                if not self.planting_ai:
                    result = {"recommended_species_list": [], "suitability_scores": [], "ecological_impact_score": 0, "advice": "AI unavailable."}
                else:
                    result = self.planting_ai.recommend_species(loc_id, prefs)

                # Fill table
                for i in self.rec_table.get_children():
                    self.rec_table.delete(i)
                for sp, sc in zip(result.get("recommended_species_list", []), result.get("suitability_scores", [])):
                    self.rec_table.insert("", tk.END, values=(sp, sc))

                self.eco_label.config(text=f"Ecological Impact: {result.get('ecological_impact_score',0)} / 100")
                self.rec_output.delete("1.0", tk.END)
                self.rec_output.insert(tk.END, result.get("advice", ""))

                # Log
                self.update_queue.enqueue({
                    "action": "species_plan",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "location_id": loc_id,
                    "preferences": prefs,
                    "recommended_species_list": result.get("recommended_species_list", []),
                    "suitability_scores": result.get("suitability_scores", []),
                    "ecological_impact_score": result.get("ecological_impact_score", 0),
                })
                self.save_data()
            finally:
                self.rec_btn.config(state=tk.NORMAL)
                self.rec_progress.config(text="")

        self.rec_btn.config(state=tk.DISABLED)
        self.rec_progress.config(text="Processing…")
        import threading
        threading.Thread(target=run_ai, daemon=True).start()

    def compute_scenario(self):
        loc_id = self.rec_location_var.get()
        chosen = [self.pref_list.get(i) for i in self.pref_list.curselection()]
        if not loc_id:
            messagebox.showwarning("Missing", "Select a location for scenario simulation.")
            return
        if not chosen:
            messagebox.showwarning("Missing", "Select at least one species.")
            return

        def worker():
            try:
                if not self.planting_ai:
                    res = {"cumulative_score": 0, "species_count": 0, "cumulative_ecological_impact": 0, "spacing": ""}
                else:
                    res = self.planting_ai.simulate_scenario(loc_id, chosen)
                self.scenario_label.config(text=f"Cumulative Score: {res['cumulative_score']} | Ecological Impact: {res['cumulative_ecological_impact']} | Spacing: {res['spacing']}")
                self.update_queue.enqueue({
                    "action": "species_scenario",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "location_id": loc_id,
                    "chosen_species": chosen,
                    "cumulative_score": res.get('cumulative_score',0),
                    "cumulative_ecological_impact": res.get('cumulative_ecological_impact',0),
                    "spacing": res.get('spacing',''),
                })
                self.save_data()
            finally:
                self.scenario_btn.config(state=tk.NORMAL)

        self.scenario_btn.config(state=tk.DISABLED)
        import threading
        threading.Thread(target=worker, daemon=True).start()

    def sort_treeview(self, tv: ttk.Treeview, col_idx: int, numeric: bool):
        items = [(tv.set(k, tv['columns'][col_idx]), k) for k in tv.get_children("")]
        if numeric:
            try:
                items = [(float(v), k) for v, k in items]
            except Exception:
                pass
        items.sort(key=lambda x: x[0])
        for index, (_, k) in enumerate(items):
            tv.move(k, '', index)

    def setup_care_scheduler_tab(self):
        tab = tk.Frame(self.notebook, bg=DARK_BACKGROUND)
        self.notebook.add(tab, text="Care Scheduler")

        self.care_list = ttk.Treeview(tab, columns=("tree", "watering", "pruning", "fertilizing"), show="headings")
        self.care_list.heading("tree", text="Tree ID")
        self.care_list.heading("watering", text="Next Watering")
        self.care_list.heading("pruning", text="Next Pruning")
        self.care_list.heading("fertilizing", text="Next Fertilizing")
        self.care_list.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        refresh = ttk.Button(tab, text="Refresh", command=self.refresh_care_schedule)
        refresh.pack(pady=8)

        self.refresh_care_schedule()

    def refresh_care_schedule(self):
        for i in self.care_list.get_children():
            self.care_list.delete(i)
        ids = list(self.tree_data.keys())
        def run_ai():
            for tid in ids:
                if not self.care_ai:
                    result = {"next_watering": "", "next_pruning": "", "next_fertilizing": ""}
                else:
                    result = self.care_ai.next_care(tid)
                self.care_list.insert("", tk.END, values=(tid, result.get("next_watering", ""), result.get("next_pruning", ""), result.get("next_fertilizing", "")))
                self.update_queue.enqueue({
                    "action": "care_schedule",
                    "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                    "tree_id": tid,
                    "next_watering": result.get("next_watering", ""),
                    "next_pruning": result.get("next_pruning", ""),
                    "next_fertilizing": result.get("next_fertilizing", ""),
                })
            self.save_data()

        import threading
        threading.Thread(target=run_ai, daemon=True).start()

    def show_login(self):
        """Show enhanced login screen with plant theme"""
        self.clear_content()

        # Create a container for the entire login view
        login_container = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        login_container.pack(fill=tk.BOTH, expand=True)

        # Left side with logo and tagline
        left_frame = tk.Frame(login_container, bg="#4CAF50", width=400)
        # Make this a fixed side panel: don't expand to fill the whole window
        left_frame.pack(side=tk.LEFT, fill=tk.Y, expand=False)
        left_frame.pack_propagate(False)  # Prevent frame from shrinking

        # Logo on the left
        logo_container = tk.Frame(left_frame, bg="#4CAF50")
        logo_container.pack(expand=True)

        # Fill the side panel with either the user's image or a procedurally drawn realistic tree
        panel_w = 400
        panel_h = max(300, self.root.winfo_height() - 60 if self.root.winfo_height() > 0 else 600)

        if LOGIN_REALISTIC_TREE:
            # Draw the improved realistic tree in the left panel
            self.draw_realistic_tree(logo_container, panel_w, panel_h)
        else:
            # Try to display the user's login image; fall back to the canvas drawing if unavailable
            if Image and ImageTk:
                try:
                    pil_img = Image.open(LOGIN_IMAGE_PATH)
                    pil_img = pil_img.convert('RGBA')

                    # Ensure the window has been drawn to get a meaningful height
                    try:
                        self.root.update_idletasks()
                    except Exception:
                        pass

                    try:
                        pil_img = pil_img.resize((panel_w, panel_h), Image.ANTIALIAS)
                    except Exception:
                        pil_img = pil_img.resize((300, 300), Image.ANTIALIAS)

                    self.login_img_tk = ImageTk.PhotoImage(pil_img)
                    img_label = tk.Label(logo_container, image=self.login_img_tk, bg="#4CAF50")
                    img_label.pack(fill=tk.BOTH, expand=True)
                    # Image already contains the tagline, so don't add a separate label here.
                except Exception:
                    # If image loading fails, draw the original canvas illustration as fallback
                    canvas = tk.Canvas(logo_container, width=300, height=300, bg="#4CAF50", highlightthickness=0)
                    canvas.pack(pady=20)

                    # Main stem
                    canvas.create_line(150, 250, 150, 80, fill="#ffffff", width=4)

                    # Draw leaves
                    # Left leaf
                    canvas.create_oval(80, 120, 130, 170, fill="#81C784", outline="", width=0)
                    canvas.create_line(150, 145, 105, 145, fill="#ffffff", width=2)

                    # Right leaf
                    canvas.create_oval(170, 120, 220, 170, fill="#81C784", outline="", width=0)
                    canvas.create_line(150, 145, 195, 145, fill="#ffffff", width=2)

                    # Top leaf
                    canvas.create_oval(120, 50, 180, 110, fill="#A5D6A7", outline="", width=0)
                    canvas.create_line(150, 145, 150, 80, fill="#ffffff", width=2)

                    # Add leaf veins
                    for i in range(3):
                        y = 130 + i * 15
                        canvas.create_line(105, y, 125, y, fill="#ffffff", width=1)
                        canvas.create_line(175, y, 195, y, fill="#ffffff", width=1)

                    for i in range(3):
                        y = 60 + i * 15
                        canvas.create_line(130, y, 170, y, fill="#ffffff", width=1)

                    # Add tagline
                    tk.Label(logo_container, text="The best app for your plants",
                             font=('Arial', 16), bg="#4CAF50", fg='white').pack(pady=10)
            else:
                # PIL not available; use original canvas drawing
                canvas = tk.Canvas(logo_container, width=300, height=300, bg="#4CAF50", highlightthickness=0)
                canvas.pack(pady=20)

                # Main stem
                canvas.create_line(150, 250, 150, 80, fill="#ffffff", width=4)

                # Draw leaves
                # Left leaf
                canvas.create_oval(80, 120, 130, 170, fill="#81C784", outline="", width=0)
                canvas.create_line(150, 145, 105, 145, fill="#ffffff", width=2)

                # Right leaf
                canvas.create_oval(170, 120, 220, 170, fill="#81C784", outline="", width=0)
                canvas.create_line(150, 145, 195, 145, fill="#ffffff", width=2)

                # Top leaf
                canvas.create_oval(120, 50, 180, 110, fill="#A5D6A7", outline="", width=0)
                canvas.create_line(150, 145, 150, 80, fill="#ffffff", width=2)

                # Add leaf veins
                for i in range(3):
                    y = 130 + i * 15
                    canvas.create_line(105, y, 125, y, fill="#ffffff", width=1)
                    canvas.create_line(175, y, 195, y, fill="#ffffff", width=1)

                for i in range(3):
                    y = 60 + i * 15
                    canvas.create_line(130, y, 170, y, fill="#ffffff", width=1)

                # Add tagline
                tk.Label(logo_container, text="The best app for your plants",
                         font=('Arial', 16), bg="#4CAF50", fg='white').pack(pady=10)

        # Right side with login form
        right_frame = tk.Frame(login_container, bg=DARK_PANEL_BG)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Login form container
        form_container = tk.Frame(right_frame, bg=DARK_PANEL_BG)
        form_container.pack(expand=True)

        # Welcome message
        tk.Label(form_container, text="Welcome Back", font=('Arial', 24, 'bold'),
                 bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=(0, 5))

        tk.Label(form_container, text="Login to your account", font=('Arial', 14),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(pady=(0, 30))

        # Username field with icon
        username_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        username_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(username_frame, text="👤", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.username_entry = tk.Entry(username_frame, font=('Arial', 14),
                                       bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                       relief=tk.SUNKEN, bd=2,
                                       insertbackground=DARK_TEXT)
        self.username_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.username_entry.insert(0, "Username")
        self.username_entry.bind("<FocusIn>", lambda e: self.username_entry.delete(0,
                                                                                   tk.END) if self.username_entry.get() == "Username" else None)
        self.username_entry.bind("<FocusOut>", lambda e: self.username_entry.insert(0,
                                                                                    "Username") if not self.username_entry.get() else None)

        # Password field with icon
        password_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        password_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(password_frame, text="🔒", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.password_entry = tk.Entry(password_frame, font=('Arial', 14),
                                       bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                       relief=tk.SUNKEN, bd=2,
                                       insertbackground=DARK_TEXT, show="*")
        self.password_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.password_entry.insert(0, "Password")
        self.password_entry.bind("<FocusIn>", lambda e: self.password_entry.delete(0,
                                                                                   tk.END) if self.password_entry.get() == "Password" else None)
        self.password_entry.bind("<FocusOut>", lambda e: self.password_entry.insert(0,
                                                                                    "Password") if not self.password_entry.get() else None)

        # Remember me checkbox
        remember_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        remember_frame.pack(pady=10, fill=tk.X, padx=40)

        remember_var = tk.BooleanVar()
        remember_check = tk.Checkbutton(remember_frame, text="Remember me",
                                        variable=remember_var,
                                        bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                        font=('Arial', 12),
                                        selectcolor=DARK_PANEL_BG,
                                        activebackground=DARK_PANEL_BG,
                                        activeforeground=DARK_TEXT)
        remember_check.pack(side=tk.LEFT)

        # Forgot password link
        tk.Label(remember_frame, text="Forgot password?", font=('Arial', 12),
                 bg=DARK_PANEL_BG, fg=DARK_PRIMARY, cursor="hand2").pack(side=tk.RIGHT)

        # Login button
        login_button = tk.Button(form_container, text="Login", command=self.login,
                                 bg=DARK_PRIMARY, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                                 relief=tk.FLAT, bd=0, pady=12,
                                 activebackground=DARK_SECONDARY)
        login_button.pack(pady=20, fill=tk.X, padx=40)

        # Sign up link
        signup_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        signup_frame.pack(pady=10)

        tk.Label(signup_frame, text="Don't have an account? ", font=('Arial', 12),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT)

        signup_link = tk.Label(signup_frame, text="Sign up", font=('Arial', 12, 'bold'),
                               bg=DARK_PANEL_BG, fg=DARK_PRIMARY, cursor="hand2")
        signup_link.pack(side=tk.LEFT)
        signup_link.bind("<Button-1>", lambda e: self.show_register())

    def login(self):
        """Handle user login with encryption"""
        username = self.username_entry.get()
        password = self.password_entry.get()

        # Check if the user hasn't changed the placeholder text
        if username == "Username" or password == "Password":
            messagebox.showerror("Error", "Please enter both username and password")
            return

        if not username or not password:
            messagebox.showerror("Error", "Please enter both username and password")
            return

        # Load encrypted user data
        user_data = self.load_encrypted_data()

        # Check if user exists
        if username not in user_data["users"]:
            messagebox.showerror("Error", "User not found")
            return

        # Get stored user information
        stored_user = user_data["users"][username]
        stored_hash = stored_user["password"]
        salt = stored_user["salt"]

        # Hash the input password with the stored salt
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        computed_hash = base64.urlsafe_b64encode(
            hashlib.sha256(key + password.encode()).digest()
        ).decode()

        # Compare computed hash with stored hash
        if computed_hash == stored_hash:
            self.current_user = username
            self.show_dashboard()
        else:
            messagebox.showerror("Error", "Invalid password")

    def show_register(self):
        """Show enhanced registration form with plant theme"""
        self.clear_content()

        # Create a container for the entire registration view
        register_container = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        register_container.pack(fill=tk.BOTH, expand=True)

        # Left side with logo and tagline
        left_frame = tk.Frame(register_container, bg="#4CAF50", width=400)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        left_frame.pack_propagate(False)  # Prevent frame from shrinking

        # Logo on the left
        logo_container = tk.Frame(left_frame, bg="#4CAF50")
        logo_container.pack(expand=True)

        # Fill the side panel with the realistic tree
        self.draw_realistic_tree(logo_container, 300, 300)

        # Add tagline
        tk.Label(logo_container, text="Create your new account",
                 font=('Arial', 16), bg="#4CAF50", fg='white').pack(pady=10)

        # Right side with registration form
        right_frame = tk.Frame(register_container, bg=DARK_PANEL_BG)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)

        # Registration form container
        form_container = tk.Frame(right_frame, bg=DARK_PANEL_BG)
        form_container.pack(expand=True)

        # Welcome message
        tk.Label(form_container, text="Register", font=('Arial', 24, 'bold'),
                 bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=(0, 5))

        tk.Label(form_container, text="Create your new account", font=('Arial', 14),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(pady=(0, 30))

        # Name field with icon
        name_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        name_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(name_frame, text="👤", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.reg_name_entry = tk.Entry(name_frame, font=('Arial', 14),
                                       bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                       relief=tk.SUNKEN, bd=2,
                                       insertbackground=DARK_TEXT)
        self.reg_name_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.reg_name_entry.insert(0, "Full Name")
        self.reg_name_entry.bind("<FocusIn>", lambda e: self.reg_name_entry.delete(0,
                                                                                   tk.END) if self.reg_name_entry.get() == "Full Name" else None)
        self.reg_name_entry.bind("<FocusOut>", lambda e: self.reg_name_entry.insert(0,
                                                                                    "Full Name") if not self.reg_name_entry.get() else None)

        # Email field with icon
        email_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        email_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(email_frame, text="✉️", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.reg_email_entry = tk.Entry(email_frame, font=('Arial', 14),
                                        bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                        relief=tk.SUNKEN, bd=2,
                                        insertbackground=DARK_TEXT)
        self.reg_email_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.reg_email_entry.insert(0, "Email")
        self.reg_email_entry.bind("<FocusIn>", lambda e: self.reg_email_entry.delete(0,
                                                                                     tk.END) if self.reg_email_entry.get() == "Email" else None)
        self.reg_email_entry.bind("<FocusOut>", lambda e: self.reg_email_entry.insert(0,
                                                                                      "Email") if not self.reg_email_entry.get() else None)

        # Username field with icon
        username_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        username_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(username_frame, text="👤", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.reg_username_entry = tk.Entry(username_frame, font=('Arial', 14),
                                           bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                           relief=tk.SUNKEN, bd=2,
                                           insertbackground=DARK_TEXT)
        self.reg_username_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.reg_username_entry.insert(0, "Username")
        self.reg_username_entry.bind("<FocusIn>", lambda e: self.reg_username_entry.delete(0,
                                                                                           tk.END) if self.reg_username_entry.get() == "Username" else None)
        self.reg_username_entry.bind("<FocusOut>", lambda e: self.reg_username_entry.insert(0,
                                                                                            "Username") if not self.reg_username_entry.get() else None)

        # Password field with icon
        password_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        password_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(password_frame, text="🔒", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.reg_password_entry = tk.Entry(password_frame, font=('Arial', 14),
                                           bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                           relief=tk.SUNKEN, bd=2,
                                           insertbackground=DARK_TEXT, show="*")
        self.reg_password_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.reg_password_entry.insert(0, "Password")
        self.reg_password_entry.bind("<FocusIn>", lambda e: self.reg_password_entry.delete(0,
                                                                                           tk.END) if self.reg_password_entry.get() == "Password" else None)
        self.reg_password_entry.bind("<FocusOut>", lambda e: self.reg_password_entry.insert(0,
                                                                                            "Password") if not self.reg_password_entry.get() else None)

        # Confirm Password field with icon
        confirm_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        confirm_frame.pack(pady=10, fill=tk.X, padx=40)

        tk.Label(confirm_frame, text="🔒", font=('Arial', 16),
                 bg=DARK_PANEL_BG, fg=DARK_SECONDARY_TEXT).pack(side=tk.LEFT, padx=(0, 10))

        self.reg_confirm_entry = tk.Entry(confirm_frame, font=('Arial', 14),
                                          bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                          relief=tk.SUNKEN, bd=2,
                                          insertbackground=DARK_TEXT, show="*")
        self.reg_confirm_entry.pack(side=tk.LEFT, fill=tk.X, expand=True)
        self.reg_confirm_entry.insert(0, "Confirm Password")
        self.reg_confirm_entry.bind("<FocusIn>", lambda e: self.reg_confirm_entry.delete(0,
                                                                                         tk.END) if self.reg_confirm_entry.get() == "Confirm Password" else None)
        self.reg_confirm_entry.bind("<FocusOut>", lambda e: self.reg_confirm_entry.insert(0,
                                                                                          "Confirm Password") if not self.reg_confirm_entry.get() else None)

        # Terms and conditions checkbox
        terms_frame = tk.Frame(form_container, bg=DARK_PANEL_BG)
        terms_frame.pack(pady=10, fill=tk.X, padx=40)

        terms_var = tk.BooleanVar()
        terms_check = tk.Checkbutton(terms_frame, text="I agree to the Terms and Conditions",
                                     variable=terms_var,
                                     bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                     font=('Arial', 12),
                                     selectcolor=DARK_PANEL_BG,
                                     activebackground=DARK_PANEL_BG,
                                     activeforeground=DARK_TEXT)
        terms_check.pack(side=tk.LEFT)

        # Register button
        register_button = tk.Button(form_container, text="Sign up", command=self.register,
                                    bg=DARK_PRIMARY, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                                    relief=tk.FLAT, bd=0, pady=12,
                                    activebackground=DARK_SECONDARY)
        register_button.pack(pady=20, fill=tk.X, padx=40)

    def register(self):
        """Handle user registration with encryption"""
        name = self.reg_name_entry.get()
        email = self.reg_email_entry.get()
        username = self.reg_username_entry.get()
        password = self.reg_password_entry.get()
        confirm = self.reg_confirm_entry.get()

        # Check if the user hasn't changed the placeholder text
        if name == "Full Name" or email == "Email" or username == "Username" or password == "Password" or confirm == "Confirm Password":
            messagebox.showerror("Error", "Please fill all fields")
            return

        if not name or not email or not username or not password or not confirm:
            messagebox.showerror("Error", "Please fill all fields")
            return

        if password != confirm:
            messagebox.showerror("Error", "Passwords do not match")
            return

        # Load encrypted user data
        user_data = self.load_encrypted_data()

        # Check if user already exists
        if username in user_data["users"]:
            messagebox.showerror("Error", "Username already exists")
            return

        # Generate salt and hash password
        salt = os.urandom(16)
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        key = base64.urlsafe_b64encode(kdf.derive(password.encode()))
        password_hash = base64.urlsafe_b64encode(
            hashlib.sha256(key + password.encode()).digest()
        ).decode()

        # Store user data
        user_data["users"][username] = {
            "name": name,
            "email": email,
            "password": password_hash,
            "salt": salt,
            "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        # Save encrypted user data
        self.save_encrypted_data(user_data)

        messagebox.showinfo("Success", "Registration successful! Please login.")
        self.show_login()

    # PORTION 2: Tree Management
    def show_dashboard(self):
        """Show main dashboard with essential features"""
        self.clear_content()

        # Change background to dark theme for the main app
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Header with logo on left
        header_frame = tk.Frame(self.main_container, bg=DARK_PRIMARY)
        header_frame.pack(fill=tk.X, pady=(0, 20))

        # Logo on left
        logo_frame = self.create_dark_logo()
        logo_frame.pack(side=tk.LEFT, padx=20, pady=10)

        # User info and controls on right
        user_frame = tk.Frame(header_frame, bg=DARK_PRIMARY)
        user_frame.pack(side=tk.RIGHT, padx=20)

        tk.Label(user_frame, text=f"User: {self.current_user}", font=('Arial', 16, 'bold'),
                 bg=DARK_PRIMARY, fg=DARK_TEXT).pack(side=tk.LEFT, padx=10)
        tk.Button(user_frame, text="Logout", command=self.logout,
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 12, 'bold'), padx=15, pady=8).pack(side=tk.LEFT, padx=5)

        # Navigation
        nav_frame = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        nav_frame.pack(fill=tk.X, pady=(0, 20))

        nav_buttons = [
            ("Dashboard", self.show_dashboard),
            ("Add Tree", self.show_add_tree),
            ("Manage Locations", self.show_manage_locations),
            ("Measurements", self.show_measurements),
            ("Activity Log", self.show_activity_log),
            ("Planning", self.show_planning),
            ("Tree Health", self.show_ai_tree_health),
            ("Backup", self.backup_data)
        ]

        for text, command in nav_buttons:
            btn = tk.Button(nav_frame, text=text, command=command,
                            bg=DARK_SECONDARY, fg='white', font=('Arial', 12, 'bold'),
                            padx=15, pady=8, relief=tk.RAISED, cursor="hand2")
            btn.pack(side=tk.LEFT, padx=5)

        # Dashboard content
        self.create_dashboard_content()

    def create_dark_logo(self):
        """Create a professional tree logo for dark theme"""
        logo_frame = tk.Frame(self.main_container, bg=DARK_PRIMARY)

        # Create a professional tree logo using canvas
        canvas = tk.Canvas(logo_frame, width=150, height=150, bg=DARK_PRIMARY, highlightthickness=0)
        canvas.pack()

        # Draw tree trunk with bark texture
        trunk_w = 20
        trunk_x = 75
        trunk_top = 90
        trunk_bottom = 140

        canvas.create_rectangle(trunk_x - trunk_w // 2, trunk_top, trunk_x + trunk_w // 2, trunk_bottom,
                                fill=DARK_SECONDARY, outline=DARK_ACCENT, width=2)

        # Bark texture lines
        for i in range(3):
            x_offset = -5 + i * 5
            canvas.create_line(trunk_x + x_offset, trunk_top + 5, trunk_x + x_offset, trunk_bottom - 5,
                               fill=DARK_ACCENT, width=1)

        # Draw multiple leaf layers for fuller tree
        # Bottom layer
        canvas.create_oval(25, 80, 125, 110, fill=DARK_PRIMARY, outline=DARK_SECONDARY, width=1)
        # Middle layer
        canvas.create_oval(15, 60, 135, 90, fill=DARK_SECONDARY, outline=DARK_PRIMARY, width=1)
        # Top layer
        canvas.create_oval(35, 40, 115, 70, fill=DARK_HIGHLIGHT, outline=DARK_SECONDARY, width=1)
        # Small top leaves
        canvas.create_oval(50, 25, 100, 50, fill=DARK_HIGHLIGHT, outline=DARK_ACCENT, width=1)

        # Add individual leaves as small circles with variation
        leaf_positions = [
            (45, 75), (55, 70), (65, 68), (75, 65), (85, 68), (95, 70), (105, 75),
            (35, 55), (45, 50), (55, 48), (65, 45), (75, 42), (85, 45), (95, 48), (105, 50), (115, 55),
            (55, 30), (65, 28), (75, 25), (85, 28), (95, 30)
        ]

        for x, y in leaf_positions:
            size = random.randint(4, 8)
            color = random.choice([DARK_PRIMARY, DARK_SECONDARY, DARK_HIGHLIGHT])
            canvas.create_oval(x - size//2, y - size//2, x + size//2, y + size//2,
                               fill=color, outline="")

        # Add roots
        root_y = trunk_bottom
        canvas.create_line(trunk_x - 8, root_y, trunk_x - 15, root_y + 10, fill=DARK_ACCENT, width=3, smooth=True)
        canvas.create_line(trunk_x + 8, root_y, trunk_x + 15, root_y + 10, fill=DARK_ACCENT, width=3, smooth=True)
        canvas.create_line(trunk_x, root_y, trunk_x, root_y + 15, fill=DARK_ACCENT, width=3, smooth=True)

        # Add title
        tk.Label(logo_frame, text="EcoRoot", font=('Arial', 20, 'bold'),
                 bg=DARK_PRIMARY, fg=DARK_TEXT).pack(pady=5)

        tk.Label(logo_frame, text="Tree Management", font=('Arial', 12, 'italic'),
                 bg=DARK_PRIMARY, fg=DARK_SECONDARY_TEXT).pack()

        return logo_frame

    def create_dashboard_content(self):
        """Create dashboard content with essential stats and graphs"""
        # Stats cards
        stats_frame = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        stats_frame.pack(fill=tk.X, pady=20)

        # Calculate statistics
        total_trees = len(self.tree_data)
        total_locations = len(self.location_graph.nodes)

        # Calculate total measurements
        total_measurements = sum(len(m) for m in self.measurements.values())

        # Three statistics cards
        stats = [
            ("Total Trees", str(total_trees), DARK_PRIMARY),
            ("Locations", str(total_locations), DARK_SECONDARY),
            ("Total Measurements", str(total_measurements), DARK_ACCENT)
        ]

        for i, (label, value, color) in enumerate(stats):
            card = tk.Frame(stats_frame, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
            card.grid(row=0, column=i, padx=15, pady=15, sticky='ew')

            tk.Label(card, text=label, font=('Arial', 14), bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=15)
            tk.Label(card, text=value, font=('Arial', 24, 'bold'), bg=DARK_PANEL_BG, fg=color).pack(pady=5)

        # Configure only 3 columns
        stats_frame.grid_columnconfigure(0, weight=1)
        stats_frame.grid_columnconfigure(1, weight=1)
        stats_frame.grid_columnconfigure(2, weight=1)

        # Graphs section
        graph_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        graph_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        tk.Label(graph_frame, text="Tree Distribution", font=('Arial', 18, 'bold'),
                 bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=10)

        # Create matplotlib figure with increased size and better layout
        fig = plt.Figure(figsize=(14, 7), facecolor=DARK_PANEL_BG)
        fig.patch.set_alpha(0.9)

        # Species distribution - Horizontal bar chart for better label visibility
        ax1 = fig.add_subplot(121)
        species_counts = {}
        for tree in self.tree_data.values():
            species = tree['species']
            species_counts[species] = species_counts.get(species, 0) + 1

        if species_counts:
            # Sort species by count for better visualization
            sorted_species = sorted(species_counts.items(), key=lambda x: x[1], reverse=True)
            species_names = [item[0] for item in sorted_species]
            counts = [item[1] for item in sorted_species]

            # Create horizontal bar chart
            bars = ax1.barh(species_names, counts, color=DARK_PRIMARY, height=0.6)

            # Add value labels
            for index, value in enumerate(counts):
                ax1.text(value, index, f' {value}', va='center', color=DARK_TEXT, fontsize=10)

            ax1.set_title('Trees by Species', color=DARK_TEXT, fontsize=14)
            ax1.set_xlabel('Count', color=DARK_TEXT, fontsize=12)
            ax1.set_ylabel('Species', color=DARK_TEXT, fontsize=12)

            # Customize ticks
            ax1.tick_params(axis='x', colors=DARK_TEXT, labelsize=10)
            ax1.tick_params(axis='y', colors=DARK_TEXT, labelsize=10)

            # Remove spines
            ax1.spines['top'].set_visible(False)
            ax1.spines['right'].set_visible(False)
            ax1.spines['bottom'].set_color(DARK_TEXT)
            ax1.spines['left'].set_color(DARK_TEXT)

            # Add grid
            ax1.grid(True, linestyle='--', alpha=0.7, color=DARK_SECONDARY_TEXT, axis='x')

            # Adjust layout
            plt.tight_layout()
        else:
            ax1.text(0.5, 0.5, 'No tree data available',
                     horizontalalignment='center', verticalalignment='center',
                     transform=ax1.transAxes, color=DARK_TEXT, fontsize=14)
            ax1.set_title('Trees by Species', color=DARK_TEXT, fontsize=14)

        # Location distribution pie chart
        ax2 = fig.add_subplot(122)
        location_counts = {}
        for tree in self.tree_data.values():
            location = tree['location']
            location_counts[location] = location_counts.get(location, 0) + 1

        if location_counts:
            # Sort locations by count
            sorted_locations = sorted(location_counts.items(), key=lambda x: x[1], reverse=True)
            location_names = [item[0] for item in sorted_locations]
            counts = [item[1] for item in sorted_locations]

            # Create pie chart
            wedges, texts, autotexts = ax2.pie(counts,
                                               labels=location_names,
                                               autopct='%1.1f%%',
                                               colors=[DARK_PRIMARY, DARK_SECONDARY, DARK_ACCENT, DARK_HIGHLIGHT],
                                               startangle=90,
                                               pctdistance=0.85,
                                               labeldistance=1.1)

            # Improve text styling
            for text in texts:
                text.set_color(DARK_TEXT)
                text.set_fontsize(10)
            for autotext in autotexts:
                autotext.set_color('white')
                autotext.set_fontsize(10)
                autotext.set_weight('bold')

            ax2.set_title('Trees by Location', color=DARK_TEXT, fontsize=14)
        else:
            ax2.text(0.5, 0.5, 'No tree data available',
                     horizontalalignment='center', verticalalignment='center',
                     transform=ax2.transAxes, color=DARK_TEXT, fontsize=14)
            ax2.set_title('Trees by Location', color=DARK_TEXT, fontsize=14)

        # Embed matplotlib figure in tkinter
        canvas = FigureCanvasTkAgg(fig, master=graph_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # AI features are accessible from the navigation via AI Center
        # Use the navigation buttons to open the AI features hub.

    def show_ai_hub(self):
        """Show AI Center page with Tree Health, Recommendations, and Care Scheduler tabs."""
        self.clear_content()
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        header = tk.Label(self.main_container, text="AI Center", font=('Arial', 24, 'bold'),
                          bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        back_btn = tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                             bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 12, 'bold'), padx=15, pady=8)
        back_btn.pack(pady=(0, 10))

        # Create notebook for AI features
        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)

        # Add the AI tabs
        self.setup_tree_health_tab()
        self.setup_ai_recommendations_tab()
        # Keep Care Scheduler available as an extra AI utility
        self.setup_care_scheduler_tab()

    def show_ai_tree_health(self):
        self.show_ai_hub()
        try:
            self.notebook.select(0)
        except Exception:
            pass
        self.show_ai_hub()
        try:
            self.notebook.select(0)
        except Exception:
            pass

    def show_ai_recommendations(self):
        self.show_ai_hub()
        try:
            self.notebook.select(1)
        except Exception:
            pass

    def show_ai_care_scheduler(self):
        self.show_ai_hub()
        try:
            self.notebook.select(2)
        except Exception:
            pass



    def show_add_tree(self):
        """Show add tree form"""
        self.clear_content()

        # Ensure dark theme
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Form header
        header = tk.Label(self.main_container, text="Add New Tree",
                          font=('Arial', 24, 'bold'), bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        # Back to Dashboard button
        tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                  bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                  padx=20, pady=10, relief=tk.RAISED).pack(pady=10)

        # Check if there are any locations
        if not self.location_graph.nodes:
            message_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
            message_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

            tk.Label(message_frame, text="No Locations Available", font=('Arial', 18, 'bold'),
                     bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=20)

            tk.Label(message_frame, text="Please add at least one location before adding trees.",
                     font=('Arial', 12), bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(pady=10)

            tk.Button(message_frame, text="Add Location", command=self.show_manage_locations,
                      bg=DARK_PRIMARY, fg='white', font=('Arial', 14, 'bold'), padx=20, pady=10).pack(pady=20)

            return

        # Main form container
        main_form = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        main_form.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        # Left column - Form fields
        left_frame = tk.Frame(main_form, bg=DARK_BACKGROUND)
        left_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 10))

        # Location selection
        location_frame = tk.LabelFrame(left_frame, text="Location", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                       font=('Arial', 14, 'bold'))
        location_frame.pack(fill=tk.X, pady=10, padx=10)

        location_var = tk.StringVar()
        location_combo = ttk.Combobox(location_frame, textvariable=location_var,
                                      values=list(self.location_graph.nodes.keys()),
                                      font=('Arial', 12), state='readonly')
        location_combo.pack(fill=tk.X, padx=10, pady=5)

        # Add location button
        tk.Button(location_frame, text="Add New Location", command=self.add_location_dialog,
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 10, 'bold'), padx=10, pady=5).pack(pady=5)

        # Tree species
        species_frame = tk.LabelFrame(left_frame, text="Species", bg=DARK_PANEL_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'))
        species_frame.pack(fill=tk.X, pady=10, padx=10)

        species_var = tk.StringVar()
        species_combo = ttk.Combobox(species_frame, textvariable=species_var,
                                     values=["Shisham (Dalbergia sissoo)", "Neem Tree (Azadirachta indica)",
                                            "Mango Tree (Mangifera indica)", "Jamun Tree (Syzygium cumini)",
                                            "Chir Pine (Pinus roxburghii)", "Willow", "Banyan (Ficus benghalensis)",
                                            "Guava Tree (Psidium guajava)", "Farash (Tamarix aphylla)", "Ber (Ziziphus jujuba)"],
                                     font=('Arial', 12), state='readonly')
        species_combo.pack(fill=tk.X, padx=10, pady=5)

        # Growth stage
        stage_frame = tk.LabelFrame(left_frame, text="Growth Stage", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                    font=('Arial', 14, 'bold'))
        stage_frame.pack(fill=tk.X, pady=10, padx=10)

        stage_var = tk.StringVar()
        stage_combo = ttk.Combobox(stage_frame, textvariable=stage_var,
                                   values=["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
                                   font=('Arial', 12), state='readonly')
        stage_combo.pack(fill=tk.X, padx=10, pady=5)

        # Planting date
        date_frame = tk.LabelFrame(left_frame, text="Planting Date", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                   font=('Arial', 14, 'bold'))
        date_frame.pack(fill=tk.X, pady=10, padx=10)

        date_var = tk.StringVar()
        date_entry = ttk.Entry(date_frame, textvariable=date_var, font=('Arial', 12))
        date_entry.pack(fill=tk.X, padx=10, pady=5)
        date_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # Right column - Tree image/info
        right_frame = tk.Frame(main_form, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, padx=(10, 0), pady=10)

        # Tree image placeholder
        image_canvas = tk.Canvas(right_frame, width=300, height=300, bg=DARK_PANEL_BG, highlightthickness=0)
        image_canvas.pack(pady=10)

        # Draw a simple tree
        # Trunk
        image_canvas.create_rectangle(140, 200, 160, 280, fill=DARK_ACCENT, outline="", width=3)
        # Leaves
        image_canvas.create_oval(100, 150, 200, 200, fill=DARK_PRIMARY, outline="", width=2)
        image_canvas.create_oval(80, 120, 180, 170, fill=DARK_SECONDARY, outline="", width=2)
        image_canvas.create_oval(110, 100, 190, 150, fill=DARK_HIGHLIGHT, outline="", width=2)

        # Tree info
        info_label = tk.Label(right_frame, text="Tree Information", font=('Arial', 16, 'bold'),
                              bg=DARK_PANEL_BG, fg=DARK_TEXT)
        info_label.pack(pady=10)

        info_text = tk.Text(right_frame, height=10, width=30, font=('Arial', 11), bg=DARK_PANEL_BG, fg=DARK_TEXT,
                            wrap=tk.WORD, state=tk.DISABLED)
        info_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        info_text.config(state=tk.NORMAL)
        info_text.insert(tk.END, "Select a species to see information about it.")
        info_text.config(state=tk.DISABLED)

        # Update info when species is selected
        def update_info(event):
            species = species_var.get()
            info = {
                "Shisham (Dalbergia sissoo)": "Hardy deciduous timber tree, grows 60–100 ft tall, prefers full sun, thrives in well-drained alluvial soils",
                "Neem Tree (Azadirachta indica)": "Evergreen tropical tree, grows 50–65 ft tall, extremely drought-tolerant, valued for medicinal and insect-repellent properties",
                "Mango Tree (Mangifera indica)": "Large evergreen fruit tree, grows 30–100 ft tall, prefers warm climates and deep, well-drained loamy soils",
                "Jamun Tree (Syzygium cumini)": "Evergreen fruit tree, grows 30–60 ft tall, thrives in warm humid climates and moist fertile soils",
                "Chir Pine (Pinus roxburghii)": "Tall evergreen conifer, grows 50–150 ft, naturally found in hilly regions, tolerant of rocky and shallow soils",
                "Willow": "Deciduous moisture-loving tree, grows 30–50 ft tall, thrives near riverbanks, wetlands, and consistently moist soils",
                "Banyan (Ficus benghalensis)": "Massive evergreen shade tree with aerial roots, can spread over large areas, highly drought-tolerant once mature",
                "Guava Tree (Psidium guajava)": "Small evergreen fruit tree, grows 10–30 ft tall, performs well in a wide range of soils including sandy and clayey types",
                "Farash (Tamarix aphylla)": "Drought-resistant evergreen tree, grows 40–60 ft tall, highly tolerant of salinity, heat, and arid desert conditions",
                "Ber (Ziziphus jujuba)": "Small hardy deciduous fruit tree, grows 15–35 ft tall, well-suited to dry, poor, and sandy soils, very drought-tolerant"
            }
            info_text.config(state=tk.NORMAL)
            info_text.delete(1.0, tk.END)
            if species in info:
                info_text.insert(tk.END, f"{species}:\n\n{info[species]}")
            else:
                info_text.insert(tk.END, "Select a species to see information about it.")
            info_text.config(state=tk.DISABLED)

        species_combo.bind('<<ComboboxSelected>>', update_info)

        # Buttons at the bottom
        button_frame = tk.Frame(left_frame, bg=DARK_BACKGROUND)
        button_frame.pack(fill=tk.X, pady=10)

        tk.Button(button_frame, text="Add Tree", command=lambda: self.add_tree(
            location_var.get(), species_var.get(), stage_var.get(), date_var.get()),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 14, 'bold'), padx=25, pady=12).pack(side=tk.LEFT, padx=10)

        tk.Button(button_frame, text="Cancel", command=self.show_dashboard,
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 14, 'bold'), padx=25, pady=12).pack(side=tk.LEFT, padx=10)

    def add_tree(self, location, species, stage, date):
        """Add a new tree to the system"""
        # Generate tree ID
        tree_id = f"TR{len(self.tree_data) + 1:04d}"

        # Create tree data
        tree_data = {
            'id': tree_id,
            'location': location,
            'species': species,
            'stage': stage,
            'date': date,
            'growth_tree': self.create_growth_tree(species, stage)
        }

        # Add to data
        self.tree_data[tree_id] = tree_data

        # Add to location graph if not exists
        if location not in self.location_graph.nodes:
            self.location_graph.add_location(location)

        # Add to update queue
        self.update_queue.enqueue({
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'action': 'Addition',
            'tree_id': tree_id,
            'details': f"Added {species} at {location}"
        })

        # Save data
        self.save_data()

        # Show success message
        messagebox.showinfo("Success", f"Tree {tree_id} added successfully")

    # PORTION 3: Location Management
    def add_location_dialog(self):
        """Show dialog to add new location"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Add New Location")
        dialog.geometry("500x350")
        dialog.configure(bg=DARK_PANEL_BG)

        # Location name
        name_frame = tk.Frame(dialog, bg=DARK_PANEL_BG)
        name_frame.pack(fill=tk.X, padx=20, pady=20)

        tk.Label(name_frame, text="Location Name:", font=('Arial', 14), bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(anchor='w')
        name_entry = ttk.Entry(name_frame, font=('Arial', 12))
        name_entry.pack(fill=tk.X, pady=5)

        # Soil type
        soil_frame = tk.LabelFrame(dialog, text="Soil Type", bg=DARK_PANEL_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'))
        soil_frame.pack(fill=tk.X, padx=20, pady=10)

        soil_var = tk.StringVar()
        soil_combo = ttk.Combobox(soil_frame, textvariable=soil_var,
                                  values=["Unknown", "Clay", "Sandy", "Loamy", "Peaty", "Chalky"],
                                  font=('Arial', 12), state='readonly')
        soil_combo.pack(fill=tk.X, padx=10, pady=5)
        soil_combo.set("Unknown")

        # Buttons
        btn_frame = tk.Frame(dialog, bg=DARK_PANEL_BG)
        btn_frame.pack(fill=tk.X, padx=20, pady=20)

        tk.Button(btn_frame, text="Add Location", command=lambda: self.add_location(
            name_entry.get(), soil_var.get(), dialog),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 12, 'bold'), padx=20, pady=8).pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Cancel", command=dialog.destroy,
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 12, 'bold'), padx=20, pady=8).pack(side=tk.LEFT, padx=5)

    def add_location(self, name, soil_type, dialog):
        """Add a new location to the system"""
        if not name:
            messagebox.showerror("Error", "Please enter a location name")
            return

        # Add location with enhanced data
        self.location_graph.add_location(name)

        # Set additional properties
        self.location_graph.nodes[name]['soil_type'] = soil_type

        self.save_data()
        messagebox.showinfo("Success", f"Location '{name}' added successfully")
        dialog.destroy()

    def show_manage_locations(self):
        """Show location management"""
        self.clear_content()

        # Ensure dark theme
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Header
        header = tk.Label(self.main_container, text="Location Management",
                          font=('Arial', 24, 'bold'), bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        # Back to Dashboard button
        tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                  bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                  padx=20, pady=10, relief=tk.RAISED).pack(pady=10)

        # Main container
        main_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        main_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        # Location table
        columns = ('Name', 'Soil', 'Trees')
        location_tree = ttk.Treeview(main_frame, columns=columns, show='headings', height=15)

        # Define headings
        for col in columns:
            location_tree.heading(col, text=col)
            location_tree.column(col, width=200)

        # Add scrollbar
        scrollbar = ttk.Scrollbar(main_frame, orient=tk.VERTICAL, command=location_tree.yview)
        location_tree.configure(yscrollcommand=scrollbar.set)

        # Pack widgets
        location_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0), pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 20))

        # Populate locations
        for name, data in self.location_graph.nodes.items():
            trees_count = len([t for t in self.tree_data.values() if t['location'] == name])
            location_tree.insert('', tk.END, values=(
                name,
                data.get('soil_type', 'Unknown'),
                trees_count
            ))

        # Location management buttons
        btn_frame = tk.Frame(main_frame, bg=DARK_PANEL_BG)
        btn_frame.pack(fill=tk.X, padx=20, pady=10)

        tk.Button(btn_frame, text="Add Location", command=self.add_location_dialog,
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 12, 'bold'), padx=15, pady=8).pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Edit Location", command=lambda: self.edit_location(location_tree),
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 12, 'bold'), padx=15, pady=8).pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Delete Location", command=lambda: self.delete_location(location_tree),
                  bg=DARK_HIGHLIGHT, fg='black', font=('Arial', 12, 'bold'), padx=15, pady=8).pack(side=tk.LEFT, padx=5)

    def edit_location(self, tree):
        """Edit selected location"""
        selected = tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a location to edit")
            return

        # Get location details
        item = tree.item(selected[0])
        name = item['values'][0]

        # Create edit dialog
        dialog = tk.Toplevel(self.root)
        dialog.title(f"Edit Location: {name}")
        dialog.geometry("500x350")
        dialog.configure(bg=DARK_PANEL_BG)

        # Location name
        name_frame = tk.Frame(dialog, bg=DARK_PANEL_BG)
        name_frame.pack(fill=tk.X, padx=20, pady=20)

        tk.Label(name_frame, text="Location Name:", font=('Arial', 14), bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(anchor='w')
        name_entry = ttk.Entry(name_frame, font=('Arial', 12))
        name_entry.insert(0, name)
        name_entry.pack(fill=tk.X, pady=5)

        # Soil type
        soil_frame = tk.LabelFrame(dialog, text="Soil Type", bg=DARK_PANEL_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'))
        soil_frame.pack(fill=tk.X, padx=20, pady=10)

        soil_var = tk.StringVar()
        soil_combo = ttk.Combobox(soil_frame, textvariable=soil_var,
                                  values=["Unknown", "Clay", "Sandy", "Loamy", "Peaty", "Chalky"],
                                  font=('Arial', 12), state='readonly')
        soil_combo.set(self.location_graph.nodes[name].get('soil_type', 'Unknown'))
        soil_combo.pack(fill=tk.X, padx=10, pady=5)

        # Buttons
        btn_frame = tk.Frame(dialog, bg=DARK_PANEL_BG)
        btn_frame.pack(fill=tk.X, padx=20, pady=20)

        tk.Button(btn_frame, text="Save Changes",
                  command=lambda: self.save_location_changes(name, name_entry.get(), soil_var.get(), dialog),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 14, 'bold'), padx=20, pady=10).pack(side=tk.LEFT, padx=10)

        tk.Button(btn_frame, text="Cancel", command=dialog.destroy,
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 14, 'bold'), padx=20, pady=10).pack(side=tk.LEFT, padx=10)

    def save_location_changes(self, old_name, new_name, soil_type, dialog):
        """Save changes to a location"""
        if not new_name:
            messagebox.showerror("Error", "Please enter a location name")
            return

        # Update location graph
        coords = self.location_graph.nodes[old_name]
        del self.location_graph.nodes[old_name]
        self.location_graph.nodes[new_name] = coords

        # Update edges
        if old_name in self.location_graph.edges:
            self.location_graph.edges[new_name] = self.location_graph.edges[old_name]
            del self.location_graph.edges[old_name]

            # Update connections
            for location in self.location_graph.edges:
                if old_name in self.location_graph.edges[location]:
                    self.location_graph.edges[location].remove(old_name)
                    if new_name not in self.location_graph.edges[location]:
                        self.location_graph.edges[location].append(new_name)

        # Update tree data
        for tree_id, tree in self.tree_data.items():
            if tree['location'] == old_name:
                tree['location'] = new_name

        # Set soil type
        self.location_graph.nodes[new_name]['soil_type'] = soil_type

        self.save_data()
        messagebox.showinfo("Success", f"Location updated successfully")
        dialog.destroy()

    def delete_location(self, tree):
        """Delete selected location"""
        selected = tree.selection()
        if not selected:
            messagebox.showerror("Error", "Please select a location to delete")
            return

        # Get location name
        item = tree.item(selected[0])
        name = item['values'][0]

        # Confirm deletion
        if messagebox.askyesno("Confirm Deletion", f"Are you sure you want to delete location '{name}'?"):
            # Remove from location graph
            self.location_graph.remove_location(name)

            # Update tree data
            trees_to_update = []
            for tree_id, tree in self.tree_data.items():
                if tree['location'] == name:
                    trees_to_update.append(tree_id)

            # Remove trees at this location
            for tree_id in trees_to_update:
                del self.tree_data[tree_id]
                if tree_id in self.measurements:
                    del self.measurements[tree_id]

            self.save_data()
            messagebox.showinfo("Success", f"Location '{name}' deleted successfully")
            self.show_manage_locations()  # Refresh the view

    # PORTION 4: Measurements and Planning
    def show_measurements(self):
        """Show measurements panel"""
        self.clear_content()

        # Ensure dark theme
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Header
        header = tk.Label(self.main_container, text="Tree Measurements",
                          font=('Arial', 24, 'bold'), bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        # Back to Dashboard button
        tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                  bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                  padx=20, pady=10, relief=tk.RAISED).pack(pady=10)

        # Main container
        main_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        main_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        # Measurement form
        form_frame = tk.Frame(main_frame, bg=DARK_PANEL_BG)
        form_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # Tree selection
        tree_frame = tk.LabelFrame(form_frame, text="Select Tree", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                   font=('Arial', 14, 'bold'))
        tree_frame.pack(fill=tk.X, pady=10)

        tree_var = tk.StringVar()
        tree_combo = ttk.Combobox(tree_frame, textvariable=tree_var,
                                  values=list(self.tree_data.keys()),
                                  font=('Arial', 12), state='readonly')
        tree_combo.pack(fill=tk.X, padx=10, pady=10)

        # Date
        date_frame = tk.LabelFrame(form_frame, text="Measurement Date", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                   font=('Arial', 14, 'bold'))
        date_frame.pack(fill=tk.X, pady=10)

        date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        date_entry = ttk.Entry(date_frame, textvariable=date_var, font=('Arial', 12))
        date_entry.pack(fill=tk.X, padx=10, pady=10)

        # Notes
        notes_frame = tk.LabelFrame(form_frame, text="Notes", bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                    font=('Arial', 14, 'bold'))
        notes_frame.pack(fill=tk.X, pady=10)

        notes_text = tk.Text(notes_frame, height=4, font=('Arial', 12), bg=DARK_PANEL_BG, fg=DARK_TEXT)
        notes_text.pack(fill=tk.X, padx=10, pady=10)

        # Add measurement button
        tk.Button(form_frame, text="Add Measurement",
                  command=lambda: self.add_measurement(tree_var.get(), date_var.get(),
                                                       notes_text.get("1.0", tk.END).strip()),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 14, 'bold'), padx=20, pady=10).pack(pady=20)

    def add_measurement(self, tree_id, date, notes):
        """Add a measurement for a tree"""
        if not tree_id:
            messagebox.showerror("Error", "Please select a tree first")
            return

        if not date or not notes:
            messagebox.showerror("Error", "Please fill in all fields")
            return

        # Initialize measurements list if not exists
        if tree_id not in self.measurements:
            self.measurements[tree_id] = []

        # Add measurement
        measurement = {
            'date': date,
            'notes': notes,
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }

        self.measurements[tree_id].append(measurement)

        # Add to update queue
        self.update_queue.enqueue({
            'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'action': 'Measurement',
            'tree_id': tree_id,
            'details': f"Added measurement for tree {tree_id}"
        })

        self.save_data()
        messagebox.showinfo("Success", f"Measurement saved for tree {tree_id}")
        self.show_measurements()  # Refresh the view

    def show_planning(self):
        """Show planning interface"""
        self.clear_content()

        # Ensure dark theme
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Planning header
        header = tk.Label(self.main_container, text="Tree Planting Seasonal",
                          font=('Arial', 24, 'bold'), bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        # Back to Dashboard button
        tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                  bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                  padx=20, pady=10, relief=tk.RAISED).pack(pady=10)

        # Main container
        main_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        main_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        # Seasonal recommendations section
        rec_frame = tk.Frame(main_frame, bg=DARK_PANEL_BG)
        rec_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # Season selector
        season_select_frame = tk.Frame(rec_frame, bg=DARK_PANEL_BG)
        season_select_frame.pack(fill=tk.X, pady=10)

        tk.Label(season_select_frame, text="Select Season:", font=('Arial', 14), bg=DARK_PANEL_BG, fg=DARK_TEXT).pack(
            side=tk.LEFT, padx=10)
        season_rec_var = tk.StringVar(value="Spring")
        season_rec_combo = ttk.Combobox(season_select_frame, textvariable=season_rec_var,
                                        values=["Spring", "Summer", "Fall", "Winter"],
                                        font=('Arial', 12), state='readonly', width=15)
        season_rec_combo.pack(side=tk.LEFT, padx=5)

        tk.Button(season_select_frame, text="Show Recommendations",
                  command=lambda: self.show_seasonal_recommendations(season_rec_var.get()),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 12), padx=15, pady=8).pack(side=tk.LEFT, padx=10)

        # Recommendations display
        self.recommendations_text = tk.Text(rec_frame, bg=DARK_PANEL_BG, fg=DARK_TEXT,
                                            font=('Arial', 12), wrap=tk.WORD, height=20)
        self.recommendations_text.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # Show initial recommendations
        self.show_seasonal_recommendations("Spring")

    def show_seasonal_recommendations(self, season):
        """Show seasonal tree recommendations"""
        recommendations = self.planning_data.get_seasonal_recommendations(season)

        # Clear text widget
        self.recommendations_text.delete(1.0, tk.END)

        # Add header
        self.recommendations_text.insert(tk.END, f"Recommended Trees for {season}:\n\n", "header")
        self.recommendations_text.tag_config("header", font=('Arial', 14, 'bold'), foreground=DARK_PRIMARY)

        # Add recommendations
        if recommendations:
            for species in recommendations:
                self.recommendations_text.insert(tk.END, f"• {species}\n", "species")
                self.recommendations_text.tag_config("species", font=('Arial', 12), foreground=DARK_TEXT)

                # Add species-specific info
                info = {
                    "Shisham (Dalbergia sissoo)": "Hardy deciduous timber tree, grows 60–100 ft tall, prefers full sun, thrives in well-drained alluvial soils",
                    "Neem Tree (Azadirachta indica)": "Evergreen tropical tree, grows 50–65 ft tall, extremely drought-tolerant, valued for medicinal and insect-repellent properties",
                    "Mango Tree (Mangifera indica)": "Large evergreen fruit tree, grows 30–100 ft tall, prefers warm climates and deep, well-drained loamy soils",
                    "Jamun Tree (Syzygium cumini)": "Evergreen fruit tree, grows 30–60 ft tall, thrives in warm humid climates and moist fertile soils",
                    "Chir Pine (Pinus roxburghii)": "Tall evergreen conifer, grows 50–150 ft, naturally found in hilly regions, tolerant of rocky and shallow soils",
                    "Willow": "Deciduous moisture-loving tree, grows 30–50 ft tall, thrives near riverbanks, wetlands, and consistently moist soils",
                    "Banyan (Ficus benghalensis)": "Massive evergreen shade tree with aerial roots, can spread over large areas, highly drought-tolerant once mature",
                    "Guava Tree (Psidium guajava)": "Small evergreen fruit tree, grows 10–30 ft tall, performs well in a wide range of soils including sandy and clayey types",
                    "Farash (Tamarix aphylla)": "Drought-resistant evergreen tree, grows 40–60 ft tall, highly tolerant of salinity, heat, and arid desert conditions",
                    "Ber (Ziziphus jujuba)": "Small hardy deciduous fruit tree, grows 15–35 ft tall, well-suited to dry, poor, and sandy soils, very drought-tolerant"
                }
                self.recommendations_text.insert(tk.END, f"  {info.get(species, '')}\n\n", "info")
                self.recommendations_text.tag_config("info", font=('Arial', 10), foreground=DARK_SECONDARY_TEXT)
        else:
            self.recommendations_text.insert(tk.END, "No specific recommendations for this season.\n\n", "info")

        # Add general advice
        self.recommendations_text.insert(tk.END, "General Planting Tips:\n", "header")
        advice = {
            "Spring": "Ideal time for planting most trees as they have the entire growing season to establish roots",
            "Summer": "Plant only if you can provide consistent watering as hot weather stresses new trees",
            "Fall": "Good time for planting as cooler temperatures reduce stress on new trees",
            "Winter": "Limited planting options, focus on tree maintenance and planning"
        }
        self.recommendations_text.insert(tk.END, f"{advice.get(season, '')}\n", "info")

    # PORTION 5: Activity Log and Data Management
    def show_activity_log(self):
        """Show activity log with filtering"""
        self.clear_content()

        # Ensure dark theme
        self.root.configure(bg=DARK_BACKGROUND)
        self.main_container.configure(bg=DARK_BACKGROUND)

        # Activity log header
        header = tk.Label(self.main_container, text="Activity Log",
                          font=('Arial', 24, 'bold'), bg=DARK_BACKGROUND, fg=DARK_TEXT)
        header.pack(pady=10)

        # Back to Dashboard button
        tk.Button(self.main_container, text="← Back to Dashboard", command=self.show_dashboard,
                  bg=DARK_BUTTON_BG, fg=DARK_TEXT, font=('Arial', 14, 'bold'),
                  padx=20, pady=10, relief=tk.RAISED).pack(pady=10)

        # Filter controls
        control_frame = tk.Frame(self.main_container, bg=DARK_BACKGROUND)
        control_frame.pack(fill=tk.X, pady=10)

        # Activity type filter
        tk.Label(control_frame, text="Activity Type:", font=('Arial', 12), bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(
            side=tk.LEFT,
            padx=10)
        type_var = tk.StringVar(value="All")
        type_combo = ttk.Combobox(control_frame, textvariable=type_var,
                                  values=["All", "Addition", "Update", "Measurement", "Deletion", "Planning"],
                                  font=('Arial', 12), state='readonly', width=15)
        type_combo.pack(side=tk.LEFT, padx=5)

        # Date range filter
        tk.Label(control_frame, text="Date Range:", font=('Arial', 12), bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(
            side=tk.LEFT,
            padx=10)
        start_date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        start_entry = ttk.Entry(control_frame, textvariable=start_date_var, font=('Arial', 12), width=10)
        start_entry.pack(side=tk.LEFT, padx=5)

        tk.Label(control_frame, text="to", font=('Arial', 12), bg=DARK_BACKGROUND, fg=DARK_TEXT).pack(side=tk.LEFT,
                                                                                                      padx=5)
        end_date_var = tk.StringVar(value=datetime.now().strftime("%Y-%m-%d"))
        end_entry = ttk.Entry(control_frame, textvariable=end_date_var, font=('Arial', 12), width=10)
        end_entry.pack(side=tk.LEFT, padx=5)

        # Apply filter button
        tk.Button(control_frame, text="Apply Filter",
                  command=lambda: self.apply_activity_filter(type_var.get(), start_date_var.get(),
                                                             end_date_var.get()),
                  bg=DARK_PRIMARY, fg='white', font=('Arial', 12), padx=15, pady=5).pack(side=tk.LEFT, padx=10)

        # Clear filter button
        tk.Button(control_frame, text="Clear Filter",
                  command=self.clear_activity_filter,
                  bg=DARK_SECONDARY, fg='white', font=('Arial', 12), padx=15, pady=5).pack(side=tk.LEFT, padx=5)

        # Clear history button
        tk.Button(control_frame, text="Clear History",
                  command=self.clear_history,
                  bg=DARK_ACCENT, fg='white', font=('Arial', 12), padx=15, pady=5).pack(side=tk.LEFT, padx=5)

        # Activity log container
        log_frame = tk.Frame(self.main_container, bg=DARK_PANEL_BG, relief=tk.RAISED, borderwidth=2)
        log_frame.pack(fill=tk.BOTH, expand=True, pady=20, padx=20)

        # Create treeview for activity log
        columns = ('ID', 'Timestamp', 'Action', 'Tree ID', 'Details')
        self.activity_tree = ttk.Treeview(log_frame, columns=columns, show='headings', height=20)

        # Define headings
        for col in columns:
            self.activity_tree.heading(col, text=col)
            self.activity_tree.column(col, width=150)

        # Add scrollbar
        scrollbar = ttk.Scrollbar(log_frame, orient=tk.VERTICAL, command=self.activity_tree.yview)
        self.activity_tree.configure(yscrollcommand=scrollbar.set)

        # Pack widgets
        self.activity_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(20, 0), pady=10)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y, padx=(0, 20))

        # Populate activity log
        self.populate_activity_log()

    def populate_activity_log(self):
        """Populate activity log with all activities"""
        # Clear existing items
        for item in self.activity_tree.get_children():
            self.activity_tree.delete(item)

        # Get all activities
        activities = self.update_queue.get_history()

        # Sort by timestamp (newest first)
        activities.sort(key=lambda x: x['timestamp'], reverse=True)

        # Populate
        for activity in activities:
            self.activity_tree.insert('', tk.END, values=(
                activity.get('id', 'N/A'),
                activity['timestamp'],
                activity['action'],
                activity.get('tree_id', 'N/A'),
                activity.get('details', '')
            ))

    def apply_activity_filter(self, activity_type, start_date, end_date):
        """Apply filters to activity log"""
        # Clear existing items
        for item in self.activity_tree.get_children():
            self.activity_tree.delete(item)

        # Parse dates
        start_dt = None
        end_dt = None

        try:
            if start_date:
                start_dt = datetime.strptime(start_date, "%Y-%m-%d")
            if end_date:
                end_dt = datetime.strptime(end_date, "%Y-%m-%d") + timedelta(days=1)  # Include end date
        except ValueError:
            messagebox.showerror("Error", "Invalid date format. Please use YYYY-MM-DD")
            return

        # Get filtered activities
        activities = self.update_queue.get_history(
            filter_type=activity_type if activity_type != "All" else None,
            start_date=start_dt,
            end_date=end_dt
        )

        # Sort by timestamp (newest first)
        activities.sort(key=lambda x: x['timestamp'], reverse=True)

        # Populate
        for activity in activities:
            self.activity_tree.insert('', tk.END, values=(
                activity.get('id', 'N/A'),
                activity['timestamp'],
                activity['action'],
                activity.get('tree_id', 'N/A'),
                activity.get('details', '')
            ))

    def clear_activity_filter(self):
        """Clear all filters from activity log"""
        # Reset filter controls
        for widget in self.main_container.winfo_children():
            if isinstance(widget, tk.Frame):
                for child in widget.winfo_children():
                    if isinstance(child, ttk.Combobox) and child.cget('values'):
                        child.current(0)
                    elif isinstance(child, ttk.Entry):
                        child.delete(0, tk.END)
                        if "date" in str(child):
                            child.insert(0, datetime.now().strftime("%Y-%m-%d"))

        # Repopulate
        self.populate_activity_log()

    def clear_history(self):
        """Clear all activity history"""
        if messagebox.askyesno("Clear History", "Are you sure you want to clear all activity history?"):
            self.update_queue.clear_history()
            self.save_data()
            self.populate_activity_log()
            messagebox.showinfo("Success", "Activity history cleared")

    def backup_data(self):
        """Create a backup of all data in simple text files on the desktop"""
        # Create backup folder with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_folder = f"EcoRoot_Backup_{timestamp}"

        # Get local path (script directory)
        local_path = os.path.dirname(__file__)
        backup_path = os.path.join(local_path, backup_folder)

        try:
            # Create backup folder on desktop
            os.makedirs(backup_path, exist_ok=True)

            # Verify folder was created
            if not os.path.exists(backup_path):
                raise Exception("Failed to create backup folder")

            # Save tree data to text file
            tree_file_path = os.path.join(backup_path, "trees.txt")
            with open(tree_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT TREE DATA\n")
                f.write("=" * 40 + "\n\n")

                for tree_id, tree in self.tree_data.items():
                    f.write(f"Tree ID: {tree_id}\n")
                    f.write(f"Location: {tree['location']}\n")
                    f.write(f"Species: {tree['species']}\n")
                    f.write(f"Growth Stage: {tree['stage']}\n")
                    f.write(f"Planting Date: {tree['date']}\n")
                    # Convert growth tree to readable format
                    if 'growth_tree' in tree and tree['growth_tree']:
                        f.write("Growth Path: ")
                        self.print_growth_tree_path(tree['growth_tree'], f)
                        f.write("\n")

                    f.write("-" * 40 + "\n\n")

            # Save locations to text file
            location_file_path = os.path.join(backup_path, "locations.txt")
            with open(location_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT LOCATIONS\n")
                f.write("=" * 40 + "\n\n")

                for name, data in self.location_graph.nodes.items():
                    f.write(f"Location: {name}\n")
                    f.write(f"Soil Type: {data.get('soil_type', 'Unknown')}\n")
                    f.write(f"Sunlight: {data.get('sunlight', 'Unknown')}\n")

                    # Count trees at this location
                    tree_count = len([t for t in self.tree_data.values() if t['location'] == name])
                    f.write(f"Trees: {tree_count}\n")
                    f.write("-" * 40 + "\n\n")

            # Save activity log to text file
            activity_file_path = os.path.join(backup_path, "activity_log.txt")
            with open(activity_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT ACTIVITY LOG\n")
                f.write("=" * 40 + "\n\n")

                # Sort activities by timestamp (newest first)
                activities = list(self.update_queue.queue)
                activities.sort(key=lambda x: x['timestamp'], reverse=True)

                for activity in activities:
                    f.write(f"ID: {activity.get('id', 'N/A')}\n")
                    f.write(f"Timestamp: {activity['timestamp']}\n")
                    f.write(f"Action: {activity['action']}\n")
                    f.write(f"Tree ID: {activity.get('tree_id', 'N/A')}\n")
                    f.write(f"Details: {activity.get('details', '')}\n")
                    f.write("-" * 40 + "\n\n")

            # Save measurements to text file
            measurement_file_path = os.path.join(backup_path, "measurements.txt")
            with open(measurement_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT MEASUREMENTS\n")
                f.write("=" * 40 + "\n\n")

                for tree_id, measurements in self.measurements.items():
                    f.write(f"Tree ID: {tree_id}\n")
                    for meas in measurements:
                        f.write(f"  Date: {meas['date']}\n")
                        f.write(f"  Notes: {meas['notes']}\n")
                    f.write("-" * 40 + "\n\n")

            # Save planning data to text file
            planning_file_path = os.path.join(backup_path, "planning.txt")
            with open(planning_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT PLANNING DATA\n")
                f.write("=" * 40 + "\n\n")

                # Seasonal recommendations
                f.write("SEASONAL RECOMMENDATIONS:\n")
                for season, trees in self.planning_data.seasonal_recommendations.items():
                    f.write(f"  {season}: {', '.join(trees)}\n")
                f.write("\n")

                # Planting schedule
                f.write("PLANTING SCHEDULE:\n")
                for planting in self.planning_data.planting_schedule:
                    f.write(f"  ID: {planting['id']}\n")
                    f.write(f"  Tree ID: {planting['tree_id']}\n")
                    f.write(f"  Location: {planting['location']}\n")
                    f.write(f"  Species: {planting['species']}\n")
                    f.write(f"  Planned Date: {planting['planned_date']}\n")
                    f.write(f"  Status: {planting['status']}\n")
                    f.write(f"  Notes: {planting['notes']}\n")
                    f.write("-" * 40 + "\n\n")

            # Create a summary file
            summary_file_path = os.path.join(backup_path, "backup_summary.txt")
            with open(summary_file_path, "w", encoding='utf-8') as f:
                f.write("ECOROOT BACKUP SUMMARY\n")
                f.write("=" * 40 + "\n\n")
                f.write(f"Backup Date: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
                f.write(f"Total Trees: {len(self.tree_data)}\n")
                f.write(f"Total Locations: {len(self.location_graph.nodes)}\n")
                f.write(f"Total Activities: {len(self.update_queue.queue)}\n")
                f.write(f"Total Measurements: {sum(len(m) for m in self.measurements.values())}\n")
                f.write(f"Backup Location: {backup_path}\n")
                f.write("\nFiles in backup:\n")
                f.write("- trees.txt: All tree information\n")
                f.write("- locations.txt: Location details\n")
                f.write("- activity_log.txt: Activity history\n")
                f.write("- measurements.txt: Tree measurements\n")
                f.write("- planning.txt: Seasonal recommendations and planting schedule\n")
                f.write("- backup_summary.txt: This summary file\n")

            # Open the backup folder on desktop
            try:
                if platform.system() == "Windows":
                    os.startfile(backup_path)
                elif platform.system() == "Darwin":  # macOS
                    subprocess.run(["open", backup_path])
                else:  # Linux
                    subprocess.run(["xdg-open", backup_path])
            except Exception as open_error:
                print(f"Could not open backup folder: {str(open_error)}")

            # Show success message
            message = f"Backup created successfully!\n\nBackup saved to local folder:\n{backup_folder}\n\n"
            message += f"Backup contains {len(self.tree_data)} trees, {len(self.location_graph.nodes)} locations, "
            message += f"{len(self.update_queue.queue)} activities, and {sum(len(m) for m in self.measurements.values())} measurements."
            messagebox.showinfo("Backup Complete", message)

            # Add to update queue
            self.update_queue.enqueue({
                'timestamp': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                'action': 'Backup',
                'tree_id': 'System',
                'details': f"Created backup folder at {backup_path}"
            })

            self.save_data()
        except Exception as e:
            error_message = f"Failed to create backup: {str(e)}"
            print(error_message)
            messagebox.showerror("Error", error_message)

    def save_data(self):
        """Save application data to files"""
        try:
            # Save tree data (handle TreeNode objects)
            tree_data_to_save = {}
            for tree_id, tree in self.tree_data.items():
                # Create a copy without the growth_tree field
                tree_copy = tree.copy()
                if 'growth_tree' in tree_copy:
                    # Convert TreeNode to a serializable format
                    tree_copy['growth_tree'] = self.serialize_growth_tree(tree_copy['growth_tree'])
                tree_data_to_save[tree_id] = tree_copy

            with open("tree_data.json", "w") as f:
                json.dump(tree_data_to_save, f, indent=4)
            print("DEBUG: tree_data.json saved successfully")

            # Save location graph
            with open("location_graph.json", "w") as f:
                json.dump({
                    'nodes': self.location_graph.nodes,
                    'edges': self.location_graph.edges,
                    'location_groups': self.location_graph.location_groups
                }, f, indent=4)
            print("DEBUG: location_graph.json saved successfully")

            # Save update queue
            with open("update_queue.json", "w") as f:
                json.dump(list(self.update_queue.queue), f, indent=4)
            print("DEBUG: update_queue.json saved successfully")

            # Save measurements
            with open("measurements.json", "w") as f:
                json.dump(self.measurements, f, indent=4)
            print("DEBUG: measurements.json saved successfully")

            # Save planning data
            with open("planning_data.json", "w") as f:
                json.dump({
                    "planting_schedule": self.planning_data.planting_schedule,
                    "seasonal_recommendations": self.planning_data.seasonal_recommendations
                }, f, indent=4)
            print("DEBUG: planning_data.json saved successfully")

        except Exception as e:
            print(f"DEBUG: Error saving data: {str(e)}")
            messagebox.showerror("Error", f"Failed to save data: {str(e)}")

    def load_data(self):
        """Load application data from files"""
        try:
            # Load tree data
            if os.path.exists("tree_data.json"):
                with open("tree_data.json", "r") as f:
                    tree_data_raw = json.load(f)
                    # Deserialize TreeNode objects
                    self.tree_data = {}
                    for tree_id, tree in tree_data_raw.items():
                        tree_copy = tree.copy()
                        if 'growth_tree' in tree_copy and tree_copy['growth_tree'] is not None:
                            tree_copy['growth_tree'] = self.deserialize_growth_tree(tree_copy['growth_tree'])
                        self.tree_data[tree_id] = tree_copy

            # Load location graph
            if os.path.exists("location_graph.json"):
                with open("location_graph.json", "r") as f:
                    data = json.load(f)
                    self.location_graph.nodes = data['nodes']
                    self.location_graph.edges = data['edges']
                    self.location_graph.location_groups = data.get('location_groups', {})

            # Load update queue
            if os.path.exists("update_queue.json"):
                with open("update_queue.json", "r") as f:
                    self.update_queue.queue = deque(json.load(f))

            # Load measurements
            if os.path.exists("measurements.json"):
                with open("measurements.json", "r") as f:
                    self.measurements = json.load(f)

            # Load planning data
            if os.path.exists("planning_data.json"):
                with open("planning_data.json", "r") as f:
                    data = json.load(f)
                    self.planning_data.planting_schedule = data.get('planting_schedule', [])
                    self.planning_data.seasonal_recommendations = data.get('seasonal_recommendations', {})

        except json.JSONDecodeError as e:
            print(f"JSON decode error: {e}")
            # Clear corrupted data
            self.tree_data = {}
            self.location_graph = LocationGraph()
            self.update_queue = UpdateQueue()
            self.measurements = {}
            self.planning_data = PlanningData()
        except Exception as e:
            print(f"Error loading data: {str(e)}")

    def clear_content(self):
        """Clear content frame"""
        for widget in self.main_container.winfo_children():
            widget.destroy()

    def create_growth_tree(self, species, current_stage):
        """Create a growth tree for a species"""
        # Define growth stages for each species
        growth_stages = {
            "Shisham (Dalbergia sissoo)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Neem Tree (Azadirachta indica)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Mango Tree (Mangifera indica)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Jamun Tree (Syzygium cumini)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Chir Pine (Pinus roxburghii)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Willow": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Banyan (Ficus benghalensis)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Guava Tree (Psidium guajava)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Farash (Tamarix aphylla)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"],
            "Ber (Ziziphus jujuba)": ["Seedling", "Sapling", "Young", "Mature", "Old Growth"]
        }

        # Create root node
        root = TreeNode("Root")

        # Build growth tree
        stages = growth_stages.get(species, ["Seedling", "Sapling", "Young", "Mature", "Old Growth"])
        current_node = root

        for stage in stages:
            new_node = current_node.add_child(stage)
            if stage == current_stage:
                current_node = new_node

        return root

    def serialize_growth_tree(self, node):
        """Convert a TreeNode to a serializable format"""
        if node is None:
            return None

        # Convert the node and its children to a dictionary
        node_dict = {
            'stage': node.stage,
            'timestamp': node.timestamp,
            'children': [self.serialize_growth_tree(child) for child in node.children]
        }

        return node_dict

    def deserialize_growth_tree(self, node_dict):
        """Convert a dictionary representation back to TreeNode"""
        if node_dict is None:
            return None

        node = TreeNode(node_dict['stage'])
        node.timestamp = node_dict['timestamp']
        node.children = [self.deserialize_growth_tree(child) for child in node_dict['children']]
        return node

    def print_growth_tree_path(self, node, file, indent=0):
        """Helper method to print growth tree path to a file"""
        file.write("  " * indent + f"└─ {node.stage}")
        if node.children:
            for child in node.children:
                self.print_growth_tree_path(child, file, indent + 1)

    def logout(self):
        """Logout user"""
        if messagebox.askyesno("Logout", "Are you sure you want to logout?"):
            self.save_data()
            self.current_user = None
            # Reset to light theme for login
            self.root.configure(bg=BACKGROUND)
            self.main_container.configure(bg=BACKGROUND)
            self.show_login()


if __name__ == "__main__":
    root = tk.Tk()
    app = EcoRootApp(root)
    root.mainloop()