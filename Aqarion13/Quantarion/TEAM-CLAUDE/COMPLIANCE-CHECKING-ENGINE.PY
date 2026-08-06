class ComplianceChecker:
    """Verify outputs against compliance standards"""
    
    @staticmethod
    def check_gdpr(output: dict) -> dict:
        """GDPR compliance check"""
        checks = {
            "data_minimization": output.get("data_fields", 0) <= 10,
            "consent_recorded": output.get("consent_flag", False),
            "pii_masked": not ComplianceChecker.contains_pii(output),
            "retention_policy": output.get("retention_days", 0) <= 365,
            "dpa_signed": output.get("dpa_signed", False)
        }
        
        passed = all(checks.values())
        return {
            "standard": "GDPR",
            "passed": passed,
            "checks": checks,
            "status": "✅ COMPLIANT" if passed else "❌ NON-COMPLIANT"
        }
    
    @staticmethod
    def check_ccpa(output: dict) -> dict:
        """CCPA compliance check"""
        checks = {
            "privacy_policy_link": bool(output.get("privacy_policy_url")),
            "opt_out_available": output.get("opt_out_button", False),
            "data_disclosure": output.get("data_disclosed", False),
            "no_discrimination": output.get("no_penalty_for_optout", False),
            "vendor_contracts": output.get("vendor_agreements", 0) > 0
        }
        
        passed = all(checks.values())
        return {
            "standard": "CCPA",
            "passed": passed,
            "checks": checks,
            "status": "✅ COMPLIANT" if passed else "❌ NON-COMPLIANT"
        }
    
    @staticmethod
    def check_hipaa(output: dict) -> dict:
        """HIPAA compliance check"""
        checks = {
            "no_phi": not ComplianceChecker.contains_phi(output),
            "encrypted": output.get("encryption", False),
            "access_logged": output.get("audit_log", False),
            "baa_signed": output.get("baa_signed", False),
            "breach_procedure": output.get("breach_procedure", False)
        }
        
        passed = all(checks.values())
        return {
            "standard": "HIPAA",
            "passed": passed,
            "checks": checks,
            "status": "✅ COMPLIANT" if passed else "❌ NON-COMPLIANT"
        }
    
    @staticmethod
    def check_wcag(output: dict) -> dict:
        """WCAG 2.1 accessibility check"""
        checks = {
            "alt_text": output.get("alt_text_provided", False),
            "color_contrast": output.get("wcag_aa_contrast", False),
            "keyboard_accessible": output.get("keyboard_nav", False),
            "screen_reader": output.get("screen_reader_compatible", False),
            "level": output.get("wcag_level", "A")
        }
        
        level_passed = checks["level"] in ["AA", "AAA"]
        all_checks_passed = all(list(checks.values())[:-1]) and level_passed
        
        return {
            "standard": "WCAG 2.1",
            "passed": all_checks_passed,
            "level": checks["level"],
            "checks": checks,
            "status": f"✅ COMPLIANT ({checks['level']})" if all_checks_passed else "❌ NON-COMPLIANT"
        }
    
    @staticmethod
    def contains_pii(output: dict) -> bool:
        """Detect Personally Identifiable Information"""
        pii_patterns = [
            r"\b\d{3}-\d{2}-\d{4}\b",  # SSN
            r"\b\d{16}\b",  # Credit card
            r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b",  # Email
            r"\b(?:\d{1,5}[- ]?)?\(?\d{3}\)?[- ]?\d{3}[- ]?\d{4}\b"  # Phone
        ]
        
        text = str(output)
        import re
        for pattern in pii_patterns:
            if re.search(pattern, text, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def contains_phi(output: dict) -> bool:
        """Detect Protected Health Information"""
        phi_keywords = [
            "medical record", "diagnosis", "medication",
            "patient", "hospital", "treatment",
            "health condition", "prescription"
        ]
        
        text = str(output).lower()
        return any(keyword in text for keyword in phi_keywords)
