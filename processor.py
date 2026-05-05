import re
import json
import pytesseract
from pytesseract import Output
from PIL import Image
from typing import List, Tuple
from thefuzz import process, fuzz
from schemas import NormalizedTest, RefRange

class MedicalReportProcessor:
    def __init__(self, db_path: str = "medical_knowledge.json"):
        with open(db_path, "r") as f:
            self.db = json.load(f)
        
        self.alias_map = {}
        for key, data in self.db.items():
            self.alias_map[data["standard_name"].lower()] = key 
            for alias in data["aliases"]:
                self.alias_map[alias.lower()] = key

    def extract_from_image_spatially(self, image: Image.Image) -> Tuple[List[str], float]:
        ocr_data = pytesseract.image_to_data(image, output_type=Output.DICT)
        rows = {}
        y_tolerance = 12 
        
        for i in range(len(ocr_data['text'])):
            text = ocr_data['text'][i].strip()
            if not text:
                continue
                
            top = ocr_data['top'][i]
            
            matched_row = next((r for r in rows.keys() if abs(top - r) <= y_tolerance), None)
            if matched_row is not None:
                rows[matched_row].append((ocr_data['left'][i], text))
            else:
                rows[top] = [(ocr_data['left'][i], text)]
        
        raw_tests = []
        for y_coord in sorted(rows.keys()):
            row_items = sorted(rows[y_coord], key=lambda x: x[0])
            row_text = " ".join([item[1] for item in row_items])
            
            if re.search(r'[a-zA-Z]{3,}', row_text) and re.search(r'\d+\.?\d*', row_text):
                noise_words = ['age', 'sex', 'patient', 'date', 'uhid', 'dr.', 'ref', 'lab']
                if not any(noise in row_text.lower() for noise in noise_words):
                    raw_tests.append(row_text)

        return raw_tests, 0.88 if raw_tests else 0.0

    def extract_from_text(self, text: str) -> Tuple[List[str], float]:
        """Fallback for typed raw text inputs with robust punctuation handling."""
        
        # FIX 1: Remove commas specifically INSIDE numbers (e.g., "11,200" -> "11200")
        # This prevents commas from breaking our number extractors later.
        clean_text = re.sub(r'(\d),(\d)', r'\1\2', text)
        
        # FIX 2: Split by Newline, Semicolon, Pipe, OR a Comma/Period followed by a space.
        # Splitting by "\.\s" prevents us from splitting decimals like "10.2".
        # Splitting by ",\s" allows us to separate inline tests like "...(Low), WBC..."
        lines = re.split(r'[\n;|]|\.\s|, ', clean_text)
        
        raw_tests = []
        for line in lines:
            line = line.strip()
            # Only keep lines that actually look like medical tests
            if re.search(r'[a-zA-Z]{2,}', line) and re.search(r'\d+\.?\d*', line):
                raw_tests.append(line)
                
        return raw_tests, 0.85 if raw_tests else 0.0

    def normalize_tests(self, raw_tests: List[str]) -> Tuple[List[NormalizedTest], float]:
        normalized = []
        
        for raw in raw_tests:
            # 1. Isolate potential test name
            words = re.findall(r'[a-zA-Z]+', raw)
            potential_name = " ".join(words[:4]) 
            
            # 2. Fuzzy String Matching against Medical DB
            match_result = process.extractOne(
                potential_name.lower(), 
                self.alias_map.keys(), 
                scorer=fuzz.token_set_ratio
            )
            
            if not match_result or match_result[1] < 75:
                continue
                
            matched_alias, score = match_result[0], match_result[1]
            db_key = self.alias_map[matched_alias]
            standard_data = self.db[db_key]
            
            # 3. Extract Numeric Values 
            # Because we stripped inner commas earlier, this safely grabs '10.2' and '11200'
            numbers = re.findall(r'\d+\.?\d*', raw)
            if not numbers:
                continue
            
            value = float(numbers[0])
            ref_range = None
            # If 3 or more numbers exist, assume [Result, Low, High] format
            if len(numbers) >= 3:
                ref_range = RefRange(low=float(numbers[-2]), high=float(numbers[-1]))
            
            # 4. Contextual Status Detection
            raw_lower = raw.lower()
            status = "normal"
            if "low" in raw_lower or (ref_range and value < ref_range.low):
                status = "low"
            elif "high" in raw_lower or "hgh" in raw_lower or (ref_range and value > ref_range.high):
                status = "high"
                
            normalized.append(NormalizedTest(
                name=standard_data["standard_name"],
                value=value,
                unit=standard_data["standard_unit"],
                status=status,
                ref_range=ref_range
            ))
            
        return normalized, 0.90 if normalized else 0.0

    def generate_summary(self, tests: List[NormalizedTest]) -> str:
        abnormalities = []
        for test in tests:
            db_key = next((k for k, v in self.db.items() if v["standard_name"] == test.name), None)
            if not db_key: continue
            
            if test.status == "low":
                abnormalities.append(self.db[db_key]["explanations"]["low"])
            elif test.status == "high":
                abnormalities.append(self.db[db_key]["explanations"]["high"])
                
        if not abnormalities:
            return "All analyzed tests appear to be within normal reference ranges."
            
        return " ".join(abnormalities)