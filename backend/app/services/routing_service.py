from __future__ import annotations

from app.schemas.enums import InspectionDecision, LatencyMode, RoutingDecision
from app.schemas.inference import ThresholdProfile


class RoutingService:
    def route(
        self,
        *,
        confidence: float,
        decision: InspectionDecision,
        risk_score: float,
        ood_score: float,
        memory_conflict_score: float,
        threshold_profile: ThresholdProfile,
    ) -> RoutingDecision:
        mode = threshold_profile.latency_mode
        if risk_score >= 0.9 or ood_score >= 0.85:
            return RoutingDecision.create_alert
        if mode == LatencyMode.speed_first:
            if confidence >= threshold_profile.ok_release_threshold - 0.08 and risk_score < 0.55:
                return RoutingDecision.accept
            return RoutingDecision.create_review_task
        if mode == LatencyMode.quality_first:
            if confidence < threshold_profile.big_model_escalation_threshold or memory_conflict_score > 0.45:
                return RoutingDecision.create_review_task
            if decision == InspectionDecision.OK and confidence < threshold_profile.ok_release_threshold:
                return RoutingDecision.call_big_model
            return RoutingDecision.accept
        if confidence >= threshold_profile.ok_release_threshold and risk_score < 0.45:
            return RoutingDecision.accept
        if confidence >= threshold_profile.big_model_escalation_threshold:
            return RoutingDecision.call_big_model
        return RoutingDecision.create_review_task


routing_service = RoutingService()

