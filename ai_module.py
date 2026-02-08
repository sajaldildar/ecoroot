import threading
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import hashlib
import os
import math

from PIL import Image

try:
    import torch
    from torchvision import models, transforms
except Exception:
    torch = None
    models = None
    transforms = None


class TreeHealthAI:
    def __init__(self):
        self.device = "cpu"
        self.model = None
        self.transform = transforms.Compose([
            transforms.Resize((224, 224)),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ]) if transforms else None

        if models and torch:
            try:
                # Prefer ResNet50 if available for stronger features
                if hasattr(models, 'resnet50'):
                    self.model = models.resnet50(weights=getattr(models, 'ResNet50_Weights').DEFAULT)
                else:
                    self.model = models.resnet18(weights=models.ResNet18_Weights.DEFAULT)
                self.model.eval()
            except Exception:
                self.model = None

    def assess_health(self, image_path: str) -> Dict:
        try:
            img = Image.open(image_path).convert("RGB")
        except Exception:
            return {
                "disease_type": "Unknown",
                "severity_score": 0,
                "growth_impact_prediction": "Low",
                "advice": "Could not open image. Please try a different file.",
            }

        # Image hash for logging/linking
        try:
            with open(image_path, 'rb') as f:
                image_hash = hashlib.sha256(f.read()).hexdigest()
        except Exception:
            image_hash = ""

        if not (self.model and self.transform and torch):
            # Fallback heuristic: brightness/green ratio to infer disease vs health
            gray = img.convert("L")
            avg = sum(gray.getdata()) / (gray.size[0] * gray.size[1])
            r, g, b = img.split()
            g_avg = sum(g.getdata()) / (g.size[0] * g.size[1])
            green_ratio = g_avg / max(1, avg)

            # Yellowing index: high red vs green suggests chlorosis
            r_avg = sum(r.getdata()) / (r.size[0] * r.size[1])
            yellowing = max(0.0, (r_avg - g_avg)) / max(1.0, r_avg)
            contrast = self._estimate_contrast(gray)

            if green_ratio > 1.25 and avg > 120 and contrast >= 0.15:
                disease = "Healthy"
                severity = 10
                impact = "Low"
                advice = "Foliage looks vigorous. Maintain watering and periodic nutrient checks."
            elif avg < 85 and green_ratio < 1.0:
                disease = "Leaf Spot"
                severity = int(60 + 25 * (1 - contrast))
                impact = "Medium"
                advice = "Darkened foliage suggests stress. Inspect for spots; prune affected leaves and apply fungicide as needed."
            else:
                disease = "Powdery Mildew"
                severity = int(40 + 20 * yellowing)
                impact = "Medium"
                advice = "Potential mildew or early stress signs. Improve airflow, avoid overhead watering, and monitor progression."
            top_preds = [
                {"label": disease, "prob": max(10, 100 - severity)},
                {"label": "Leaf Spot" if disease != "Leaf Spot" else "Powdery Mildew", "prob": max(5, int(50 * yellowing))},
                {"label": "Healthy" if disease != "Healthy" else "Powdery Mildew", "prob": max(5, int(40 * green_ratio))},
            ]
            return {
                "disease_type": disease,
                "severity_score": severity,
                "growth_impact_prediction": impact,
                "advice": advice,
                "top_predictions": top_preds,
                "image_hash": image_hash,
            }

        try:
            tensor = self.transform(img).unsqueeze(0)
            with torch.no_grad():
                logits = self.model(tensor)
                probs = torch.softmax(logits, dim=1)
                # Map top3 to disease labels (placeholder mapping)
                values, indices = torch.topk(probs, k=min(3, probs.shape[1]), dim=1)
                values = values.squeeze(0).tolist()
                indices = indices.squeeze(0).tolist()
                disease_labels = ["Healthy", "Leaf Spot", "Powdery Mildew", "Rust", "Blight"]
                top_predictions = []
                for i, p in zip(indices, values):
                    label = disease_labels[i % len(disease_labels)]
                    top_predictions.append({"label": label, "prob": int(p * 100)})
                top_prob = max(values) if values else 0.6
                severity = int((1 - top_prob) * 100)
        except Exception:
            severity = 40
            top_predictions = [{"label": "Leaf Spot", "prob": 35}, {"label": "Powdery Mildew", "prob": 30}, {"label": "Healthy", "prob": 25}]

        # Map severity to disease/impact heuristics
        if severity <= 20:
            disease = "Healthy"
            impact = "Low"
            advice = "Tree appears healthy. Maintain regular watering and monitor for pests."
        elif severity <= 50:
            disease = "Powdery Mildew"
            impact = "Medium"
            advice = "Light disease risk. Improve airflow, avoid overhead watering, and monitor leaf surfaces."
        else:
            disease = "Leaf Spot"
            impact = "High"
            advice = "Elevated disease risk. Prune affected areas, sanitize tools, and consider targeted fungicide."

        return {
            "disease_type": disease,
            "severity_score": int(severity),
            "growth_impact_prediction": impact,
            "advice": advice,
            "top_predictions": top_predictions,
            "image_hash": image_hash,
        }

    @staticmethod
    def _estimate_contrast(gray_img: Image.Image) -> float:
        # Simple RMS contrast estimator
        pixels = list(gray_img.getdata())
        mean = sum(pixels) / len(pixels)
        var = sum((p - mean) ** 2 for p in pixels) / max(1, len(pixels))
        std = math.sqrt(var)
        return std / 255.0


class PlantingAI:
    def __init__(self, location_graph, planning_data):
        self.location_graph = location_graph
        self.planning_data = planning_data

    def recommend(self, tree_type: Optional[str], location_id: str) -> Dict:
        loc = self.location_graph.nodes.get(location_id)
        if not loc:
            return {
                "recommended_tree": "",
                "suitability_score": 0,
                "advice": "Location not found.",
            }

        soil = (loc.get("soil_type") or "Unknown").lower()
        sun = (loc.get("sunlight") or "Unknown").lower()

        # Simple species knowledge base
        species_db = [
            {"name": "Neem", "soil": ["loam", "sandy"], "sun": ["full", "partial"], "type": "Evergreen"},
            {"name": "Mango", "soil": ["loam"], "sun": ["full"], "type": "Fruit"},
            {"name": "Guava", "soil": ["loam", "clay"], "sun": ["full", "partial"], "type": "Fruit"},
            {"name": "Willow", "soil": ["clay"], "sun": ["partial"], "type": "Deciduous"},
            {"name": "Jamun", "soil": ["loam"], "sun": ["full"], "type": "Fruit"},
        ]

        season = self.planning_data.get_season(datetime.now().month)

        best = (None, -1)
        for sp in species_db:
            score = 50
            if soil in sp["soil"]:
                score += 20
            if sun in sp["sun"]:
                score += 20
            if tree_type and sp["type"].lower() == tree_type.lower():
                score += 10
            # Light seasonal bias
            if season == "Spring" and sp["type"] in ["Fruit", "Evergreen"]:
                score += 5
            if score > best[1]:
                best = (sp, score)

        sp, score = best
        if not sp:
            return {
                "recommended_tree": "",
                "suitability_score": 0,
                "advice": "No suitable species found.",
            }

        advice = f"{sp['name']} suits {soil} soil and {sun} light. Plant in {season}."
        return {"recommended_tree": sp["name"], "suitability_score": int(score), "advice": advice}

    def recommend_species(self, location_id: str, tree_preferences: Optional[List[str]] = None) -> Dict:
        loc = self.location_graph.nodes.get(location_id)
        if not loc:
            return {
                "recommended_species_list": [],
                "suitability_scores": [],
                "ecological_impact_score": 0,
                "advice": "Location not found.",
            }

        soil = (loc.get("soil_type") or "unknown").lower()
        sun = (loc.get("sunlight") or "unknown").lower()
        space = int(loc.get("space", 10)) if isinstance(loc.get("space", 10), (int, float, str)) else 10
        try:
            space = int(space)
        except Exception:
            space = 10

        # Knowledge base with ecological weights (toy values)
        kb = [
            {"name": "Neem", "soil": ["loam", "sandy"], "sun": ["full", "partial"], "space": 6, "co2": 70, "biodiv": 60},
            {"name": "Mango", "soil": ["loam"], "sun": ["full"], "space": 8, "co2": 80, "biodiv": 65},
            {"name": "Guava", "soil": ["loam", "clay"], "sun": ["full", "partial"], "space": 5, "co2": 60, "biodiv": 55},
            {"name": "Willow", "soil": ["clay"], "sun": ["partial"], "space": 10, "co2": 85, "biodiv": 70},
            {"name": "Jamun", "soil": ["loam"], "sun": ["full"], "space": 7, "co2": 75, "biodiv": 68},
        ]

        season = getattr(self.planning_data, "get_season", lambda m: "Spring")(datetime.now().month)

        ranked = []
        for sp in kb:
            score = 40
            if soil in sp["soil"]:
                score += 20
            if sun in sp["sun"]:
                score += 20
            # Space penalty if insufficient
            if space >= sp["space"]:
                score += 10
            else:
                score -= 10
            # Preferences boost
            if tree_preferences and sp["name"] in tree_preferences:
                score += 10
            # Seasonal nudge
            if season in ("Spring", "Fall"):
                score += 5

            # Ecological impact blend
            eco = int(0.6 * sp["co2"] + 0.4 * sp["biodiv"])
            total = int(0.7 * score + 0.3 * eco)
            ranked.append((sp["name"], total, eco))

        ranked.sort(key=lambda x: x[1], reverse=True)
        species = [r[0] for r in ranked]
        scores = [r[1] for r in ranked]
        eco_avg = int(sum(r[2] for r in ranked) / max(1, len(ranked)))

        advice = (
            f"Top match: {species[0]} with suitability {scores[0]} if available. "
            f"Average ecological impact score across options is {eco_avg}. "
            f"Consider spacing of {space}m and {sun} light conditions when planting."
            if species
            else "No suitable species found; update location soil/sun/space settings."
        )

        return {
            "recommended_species_list": species,
            "suitability_scores": scores,
            "ecological_impact_score": eco_avg,
            "advice": advice,
        }

    def simulate_scenario(self, location_id: str, chosen_species: List[str]) -> Dict:
        # Compute cumulative ecological score for a set of species
        base = self.recommend_species(location_id, chosen_species)
        total_score = sum(base.get("suitability_scores", []))
        count = len(base.get("suitability_scores", []))
        cumulative_impact = int(base.get("ecological_impact_score", 0) * max(1, count))
        spacing_advice = "; ".join([f"{s}: ≥{6 if s!='Willow' else 10}m" for s in base.get("recommended_species_list", [])[:3]])
        return {
            "cumulative_score": total_score,
            "species_count": count,
            "cumulative_ecological_impact": cumulative_impact,
            "spacing": spacing_advice,
        }


class GrowthAI:
    def __init__(self, tree_data, location_graph):
        self.tree_data = tree_data
        self.location_graph = location_graph

    def simulate_growth(self, tree_id: str, years: int = 5) -> Dict:
        info = self.tree_data.get(tree_id)
        if not info:
            return {
                "predicted_height": 0.0,
                "predicted_canopy_size": 0.0,
                "estimated_CO2_absorption": 0.0,
                "future_health_risk": "High",
                "series": {"years": [], "height": [], "canopy": [], "co2": []},
            }

        species = info.get("species", "Generic")
        location = info.get("location")
        loc = self.location_graph.nodes.get(location, {}) if self.location_graph else {}
        sun = (loc.get("sunlight") or "partial").lower()
        soil = (loc.get("soil_type") or "loam").lower()

        # Base growth parameters per species (toy values)
        base_height_gain = {
            "Neem": 0.7, "Mango": 0.6, "Guava": 0.5, "Willow": 0.9, "Jamun": 0.65
        }.get(species.split()[0], 0.55)

        # Environmental modifiers
        sun_factor = 1.0 if sun == "full" else 0.85
        soil_factor = 1.0 if soil in ("loam", "sandy") else 0.9
        env = sun_factor * soil_factor

        # Generate time series
        ys = list(range(1, years + 1))
        height_series = []
        canopy_series = []
        co2_series = []
        # Confidence bands (simple +/- variance based on env)
        height_low = []
        height_high = []
        canopy_low = []
        canopy_high = []
        co2_low = []
        co2_high = []

        height = info.get("height", 1.0)
        canopy = info.get("canopy", 1.0)
        for y in ys:
            height += base_height_gain * env
            canopy += 0.6 * env
            co2 = 12.0 * env + 0.3 * height  # kg/year estimate
            height_series.append(round(height, 2))
            canopy_series.append(round(canopy, 2))
            co2_series.append(round(co2, 2))
            # Variance magnitude inversely related to env
            var = max(0.05, 0.2 - 0.1 * env)
            height_low.append(round(height * (1 - var), 2))
            height_high.append(round(height * (1 + var), 2))
            canopy_low.append(round(canopy * (1 - var), 2))
            canopy_high.append(round(canopy * (1 + var), 2))
            co2_low.append(round(co2 * (1 - var), 2))
            co2_high.append(round(co2 * (1 + var), 2))

        predicted_height = height_series[-1] if height_series else 0.0
        predicted_canopy = canopy_series[-1] if canopy_series else 0.0
        estimated_co2 = co2_series[-1] if co2_series else 0.0

        # Health risk heuristic: low env factor or small gains => higher risk
        risk = "Low" if env >= 0.95 else ("Medium" if env >= 0.85 else "High")

        return {
            "predicted_height": predicted_height,
            "predicted_canopy_size": predicted_canopy,
            "estimated_CO2_absorption": estimated_co2,
            "future_health_risk": risk,
            "series": {
                "years": ys,
                "height": height_series,
                "canopy": canopy_series,
                "co2": co2_series,
                "height_ci": {"low": height_low, "high": height_high},
                "canopy_ci": {"low": canopy_low, "high": canopy_high},
                "co2_ci": {"low": co2_low, "high": co2_high},
            },
        }


class RegionalForecastAI:
    def __init__(self, update_queue_path: str = "update_queue.json"):
        self.update_queue_path = update_queue_path

    def forecast(self) -> Dict:
        # Simple aggregation of recent disease logs to estimate local risk
        try:
            import json
            if os.path.exists(self.update_queue_path):
                with open(self.update_queue_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
            else:
                data = []
        except Exception:
            data = []

        counts = {}
        for item in data if isinstance(data, list) else []:
            if item.get('action') in ('tree_health', 'tree_health_advanced'):
                dt = item.get('disease_type') or item.get('health_status')
                loc = item.get('location_id') or 'unknown'
                key = (loc, dt)
                counts[key] = counts.get(key, 0) + 1

        alerts = []
        for (loc, dt), c in counts.items():
            if c >= 3:  # heuristic threshold
                alerts.append({"location": loc, "disease": dt, "cases": c, "risk": "High"})
            elif c == 2:
                alerts.append({"location": loc, "disease": dt, "cases": c, "risk": "Medium"})

        return {
            "alerts": alerts,
            "summary": {"total_alerts": len(alerts)},
        }


class CareSchedulerAI:
    def __init__(self, tree_data):
        self.tree_data = tree_data

    def next_care(self, tree_id: str) -> Dict:
        now = datetime.now()
        info = self.tree_data.get(tree_id, {})
        stage = info.get("stage", "Sapling")
        species = info.get("species", "Generic")

        # Rules
        water_days = 5 if stage in ("Seedling", "Sapling") else 10
        prune_month = 1  # January
        fertilize_month = 3  # March

        next_watering = now + timedelta(days=water_days)

        # Next prune: upcoming prune_month
        prune_year = now.year + (1 if now.month > prune_month else 0)
        next_pruning = datetime(prune_year, prune_month, 15)

        fert_year = now.year + (1 if now.month > fertilize_month else 0)
        next_fertilizing = datetime(fert_year, fertilize_month, 10)

        return {
            "next_watering": next_watering.isoformat(),
            "next_pruning": next_pruning.isoformat(),
            "next_fertilizing": next_fertilizing.isoformat(),
            "species": species,
            "stage": stage,
        }
