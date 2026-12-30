import json
import logging
from datetime import datetime
from typing import Optional, Dict, Any, List
from app.core.config import settings

logger = logging.getLogger(__name__)


class AIAnalysisResult:
    def __init__(
        self,
        summary: str,
        needs_mentioned: List[str],
        constraints_circumstances: List[str],
        missing_info: List[str],
        discrepancies: List[str],
        proposed_priority: int,
        priority_reasons: List[str],
        uncertainty_level: int,
        needs_human_review: List[str],
        model_used: str,
        error: Optional[str] = None
    ):
        self.summary = summary
        self.needs_mentioned = needs_mentioned
        self.constraints_circumstances = constraints_circumstances
        self.missing_info = missing_info
        self.discrepancies = discrepancies
        self.proposed_priority = proposed_priority
        self.priority_reasons = priority_reasons
        self.uncertainty_level = uncertainty_level
        self.needs_human_review = needs_human_review
        self.model_used = model_used
        self.error = error
        self.analysis_timestamp = datetime.utcnow()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "summary": self.summary,
            "needs_mentioned": self.needs_mentioned,
            "constraints_circumstances": self.constraints_circumstances,
            "missing_info": self.missing_info,
            "discrepancies": self.discrepancies,
            "proposed_priority": self.proposed_priority,
            "priority_reasons": self.priority_reasons,
            "uncertainty_level": self.uncertainty_level,
            "needs_human_review": self.needs_human_review,
            "analysis_timestamp": self.analysis_timestamp.isoformat(),
            "model_used": self.model_used,
            "error": self.error,
        }


class AIService:
    def __init__(self):
        self.enabled = settings.AI_ENABLED and bool(settings.GEMINI_API_KEY)
        self.model_name = settings.GEMINI_MODEL
        self._client = None
        if self.enabled:
            self._init_client()

    def _init_client(self):
        try:
            import google.generativeai as genai
            genai.configure(api_key=settings.GEMINI_API_KEY)
            self._client = genai.GenerativeModel(self.model_name)
            logger.info(f"AI service initialized with model: {self.model_name}")
        except Exception as e:
            logger.warning(f"Failed to initialize AI client: {e}")
            self.enabled = False
            self._client = None

    def is_available(self) -> bool:
        return self.enabled and self._client is not None

    def get_status(self) -> Dict[str, Any]:
        return {
            "enabled": settings.AI_ENABLED,
            "configured": bool(settings.GEMINI_API_KEY),
            "available": self.is_available(),
            "model": self.model_name if self.is_available() else None,
        }

    def analyze_request(self, request_data: Dict[str, Any]) -> AIAnalysisResult:
        if not self.is_available():
            return AIAnalysisResult(
                summary="AI analysis unavailable: Gemini API key not configured or service disabled.",
                needs_mentioned=[],
                constraints_circumstances=[],
                missing_info=["AI analysis not performed - service unavailable"],
                discrepancies=[],
                proposed_priority=0,
                priority_reasons=["AI analysis not available"],
                uncertainty_level=100,
                needs_human_review=["All aspects require human review due to AI unavailability"],
                model_used="none",
                error="AI service not available"
            )

        prompt = self._build_analysis_prompt(request_data)
        
        try:
            response = self._client.generate_content(prompt)
            return self._parse_response(response.text)
        except Exception as e:
            logger.error(f"AI analysis failed: {e}")
            return AIAnalysisResult(
                summary=f"AI analysis failed: {str(e)}",
                needs_mentioned=[],
                constraints_circumstances=[],
                missing_info=["AI analysis failed due to technical error"],
                discrepancies=[],
                proposed_priority=0,
                priority_reasons=["Technical error during analysis"],
                uncertainty_level=100,
                needs_human_review=["All aspects require human review due to analysis failure"],
                model_used=self.model_name,
                error=str(e)
            )

    def _build_analysis_prompt(self, request_data: Dict[str, Any]) -> str:
        return f"""You are an analytical assistant for a humanitarian assistance platform. Analyze the following assistance request and provide a structured assessment.

REQUEST DATA:
- Request Number: {request_data.get('request_number', 'N/A')}
- Service: {request_data.get('service_name', 'N/A')}
- Need Description: {request_data.get('need_description', 'N/A')}
- Additional Info: {request_data.get('additional_info', 'N/A')}
- Beneficiary Profile:
  - Household Size: {request_data.get('household_size', 'N/A')}
  - Monthly Income: {request_data.get('monthly_income', 'N/A')}
  - Housing Type: {request_data.get('housing_type', 'N/A')}
  - Disability: {request_data.get('has_disability', 'N/A')}
  - Medical Conditions: {request_data.get('medical_conditions', 'N/A')}
  - Special Circumstances: {request_data.get('special_circumstances', 'N/A')}

Provide a JSON response with the following structure:
{{
  "summary": "Concise summary of the situation (2-3 sentences)",
  "needs_mentioned": ["List of explicit needs mentioned"],
  "constraints_circumstances": ["List of constraints, vulnerabilities, or circumstances"],
  "missing_info": ["List of information gaps that would help assessment"],
  "discrepancies": ["List of any inconsistencies or discrepancies found"],
  "proposed_priority": 0-100,
  "priority_reasons": ["Reasons for the proposed priority level"],
  "uncertainty_level": 0-100,
  "needs_human_review": ["Aspects requiring human judgment"]
}}

SAFETY RULES - YOU MUST FOLLOW THESE:
1. NEVER use words like "lie", "fraud", "deception", "dishonest", "cheat", or similar accusations
2. NEVER make medical diagnoses or recommend treatments
3. NEVER decide on approval or rejection of assistance
4. Distinguish between: confirmed contradiction, missing information, explainable difference, temporal change, realistic constraint, undocumented information
5. Separate medical urgency from humanitarian priority
6. Flag uncertainty clearly
7. All assessments are advisory only - final decisions require human review"""

    def _parse_response(self, text: str) -> AIAnalysisResult:
        try:
            start = text.find('{')
            end = text.rfind('}') + 1
            if start >= 0 and end > start:
                json_str = text[start:end]
                data = json.loads(json_str)
            else:
                raise ValueError("No JSON found in response")
            
            return AIAnalysisResult(
                summary=data.get("summary", ""),
                needs_mentioned=data.get("needs_mentioned", []),
                constraints_circumstances=data.get("constraints_circumstances", []),
                missing_info=data.get("missing_info", []),
                discrepancies=data.get("discrepancies", []),
                proposed_priority=max(0, min(100, data.get("proposed_priority", 50))),
                priority_reasons=data.get("priority_reasons", []),
                uncertainty_level=max(0, min(100, data.get("uncertainty_level", 50))),
                needs_human_review=data.get("needs_human_review", []),
                model_used=self.model_name,
            )
        except Exception as e:
            logger.warning(f"Failed to parse AI response: {e}")
            return AIAnalysisResult(
                summary="AI response parsing failed",
                needs_mentioned=[],
                constraints_circumstances=[],
                missing_info=["AI analysis produced unparseable output"],
                discrepancies=[],
                proposed_priority=0,
                priority_reasons=["Parse error"],
                uncertainty_level=100,
                needs_human_review=["All aspects require human review"],
                model_used=self.model_name,
                error=f"Parse error: {str(e)}"
            )


ai_service = AIService()