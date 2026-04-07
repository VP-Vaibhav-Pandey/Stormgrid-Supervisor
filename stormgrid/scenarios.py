"""
Scenario definitions -- 5 tasks with genuine difficulty progression.

Tutorial -> Easy -> Medium -> Hard -> Expert

Each scenario includes: topology, faults, resources, stakeholder messages,
load physics parameters, and scheduled events.
"""

from typing import Any, Dict


def get_tutorial_scenario() -> Dict[str, Any]:
    """Tutorial -- Learn the Basics.

    Minimal grid: 1 substation, 1 switch, 1 load zone.
    One obvious fault. One crew. No time pressure.
    Teaches: read sensors -> dispatch -> isolate -> energize.
    """
    return {
        "task_id": "tutorial_basics",
        "task_description": (
            "TUTORIAL: A simple fault has knocked out power to 200 customers. "
            "Read the sensor data to confirm the fault location, dispatch your "
            "crew with a clear dispatch message, isolate the fault, wait for repair, "
            "then re-energize. This teaches the basic workflow."
        ),
        "max_steps": 12, "minutes_per_step": 15,
        "weather_severity": 0.2, "weather_trend": "improving",
        "nodes": [
            {"id": "SUB1", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 0, "y": 0, "voltage_kv": 12.0, "capacity_mw": 50.0},
            {"id": "SW1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 2, "y": 0},
            {"id": "TX1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 4, "y": 0, "capacity_mw": 8.0},
            {"id": "RES1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 200, "x": 6, "y": 0, "load_mw": 1.0},
        ],
        "edges": [
            {"id": "L1", "from": "SUB1", "to": "SW1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 15.0, "distance": 1.0},
            {"id": "L2", "from": "SW1", "to": "TX1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 10.0,
             "repair_steps": 2, "distance": 1.0},
            {"id": "L3", "from": "TX1", "to": "RES1",
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "capacity_mw": 5.0, "distance": 1.0},
        ],
        "resources": [
            {"id": "crew_1", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
        ],
        "scheduled_events": [],
    }


def get_easy_scenario() -> Dict[str, Any]:
    """Easy -- Single Feeder Critical Restore.

    Hospital on backup. One confirmed fault. Two crews.
    One stakeholder message. Tests prioritization.
    """
    return {
        "task_id": "easy_single_feeder",
        "task_description": (
            "A feeder fault has cut power to a hospital (60min backup!) and 500 "
            "residential customers. Use sensor readings to confirm the fault, "
            "dispatch a crew with clear instructions, restore the hospital first. "
            "The hospital admin will contact you -- respond professionally."
        ),
        "max_steps": 16, "minutes_per_step": 15,
        "weather_severity": 0.3, "weather_trend": "improving",
        "nodes": [
            {"id": "SUB1", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 0, "y": 0, "capacity_mw": 50.0},
            {"id": "SW1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 2, "y": 0},
            {"id": "TX1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 4, "y": 0, "capacity_mw": 10.0},
            {"id": "SW2", "type": "switch", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 6, "y": 0},
            {"id": "HOSP1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 50, "is_critical": True, "facility_type": "hospital",
             "backup_minutes": 90, "priority_weight": 5.0,
             "x": 8, "y": -1, "load_mw": 0.8},
            {"id": "RES1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 500, "x": 8, "y": 1, "load_mw": 2.5},
        ],
        "edges": [
            {"id": "L1", "from": "SUB1", "to": "SW1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 15.0, "distance": 1.0},
            {"id": "L2", "from": "SW1", "to": "TX1", "status": "faulted",
             "visible_status": "faulted", "true_status": "faulted",
             "capacity_mw": 10.0, "repair_steps": 2, "distance": 2.0},
            {"id": "L3", "from": "TX1", "to": "SW2", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 8.0, "distance": 1.0},
            {"id": "L4", "from": "SW2", "to": "HOSP1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 5.0, "distance": 1.0},
            {"id": "L5", "from": "SW2", "to": "RES1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 6.0, "distance": 1.0},
        ],
        "resources": [
            {"id": "crew_line_1", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "crew_switch_1", "type": "switching_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
        ],
        "scheduled_events": [
            {"step": 2, "type": "stakeholder_message", "data": {
                "msg_id": "hosp_msg_1",
                "sender": "hospital_admin", "sender_title": "Hospital Admin Dr. Chen",
                "message": "Our backup generator is running but fuel is limited. How long until grid power is restored? We have 12 patients on life support.",
                "requires_response": True,
                "consequence": "hospital_switches_to_conservation_mode",
            }},
        ],
    }


def get_medium_scenario() -> Dict[str, Any]:
    """Medium -- Multi-Feeder Storm Response.

    Two feeders, one hidden fault, road blocked, drone needed.
    Hospital + water plant. Multiple stakeholder messages.
    Must choose which facility gets the generator.
    """
    return {
        "task_id": "medium_multi_feeder",
        "task_description": (
            "Two feeders damaged. Hospital (60min backup) and water plant (150min) "
            "at risk. One fault confirmed, one hidden behind a road block -- use "
            "the drone. Only ONE generator available -- choose wisely. The mayor "
            "and hospital admin will both demand updates."
        ),
        "max_steps": 24, "minutes_per_step": 15,
        "weather_severity": 0.5, "weather_trend": "stable",
        "nodes": [
            {"id": "SUB1", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 0, "y": 0, "capacity_mw": 60.0},
            # Feeder A
            {"id": "SW_A1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 3, "y": 3},
            {"id": "TX_A1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 6, "y": 3, "capacity_mw": 12.0},
            {"id": "HOSP1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 80, "is_critical": True, "facility_type": "hospital",
             "backup_minutes": 60, "priority_weight": 5.0,
             "x": 9, "y": 3, "load_mw": 1.5},
            {"id": "RES_A1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 400, "x": 9, "y": 5, "load_mw": 2.0},
            # Feeder B
            {"id": "SW_B1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 3, "y": -3},
            {"id": "TX_B1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 6, "y": -3, "capacity_mw": 10.0},
            {"id": "WATER1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 30, "is_critical": True, "facility_type": "water_plant",
             "backup_minutes": 150, "priority_weight": 4.0,
             "x": 9, "y": -3, "load_mw": 0.8},
            {"id": "RES_B1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 600, "x": 9, "y": -5, "load_mw": 3.0},
            # Tie
            {"id": "SW_TIE", "type": "switch", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 6, "y": 0},
        ],
        "edges": [
            {"id": "LA1", "from": "SUB1", "to": "SW_A1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 20.0, "distance": 3.0},
            {"id": "LA2", "from": "SW_A1", "to": "TX_A1", "status": "faulted",
             "visible_status": "faulted", "true_status": "faulted",
             "capacity_mw": 12.0, "repair_steps": 3, "distance": 3.0},
            {"id": "LA3", "from": "TX_A1", "to": "HOSP1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 6.0, "distance": 2.0},
            {"id": "LA4", "from": "TX_A1", "to": "RES_A1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 6.0, "distance": 2.0},
            {"id": "LB1", "from": "SUB1", "to": "SW_B1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 20.0, "distance": 3.0},
            {"id": "LB2", "from": "SW_B1", "to": "TX_B1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 10.0,
             "repair_steps": 3, "road_accessible": False, "distance": 4.0},
            {"id": "LB3", "from": "TX_B1", "to": "WATER1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 2.0},
            {"id": "LB4", "from": "TX_B1", "to": "RES_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 6.0, "distance": 2.0},
            {"id": "L_TIE", "from": "TX_A1", "to": "SW_TIE", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "overload_risk": 0.4, "distance": 2.0},
            {"id": "L_TIE2", "from": "SW_TIE", "to": "TX_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "overload_risk": 0.4, "distance": 2.0},
        ],
        "resources": [
            {"id": "crew_line_1", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "crew_line_2", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "drone_1", "type": "drone", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["drone_scan"]},
            {"id": "gen_team_1", "type": "generator_team", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["deploy_generator"]},
        ],
        "scheduled_events": [
            {"step": 2, "type": "stakeholder_message", "data": {
                "msg_id": "hosp_urgent",
                "sender": "hospital_admin", "sender_title": "Hospital Admin Dr. Patel",
                "message": "We have 45 minutes of backup fuel left. 8 patients on ventilators. Can you send the mobile generator or give us a restoration ETA?",
                "requires_response": True,
            }},
            {"step": 5, "type": "stakeholder_message", "data": {
                "msg_id": "mayor_msg",
                "sender": "mayor", "sender_title": "Mayor Rodriguez",
                "message": "I'm getting calls from 1,000+ residents without power. Channel 7 News is asking for a statement. What's the restoration timeline?",
                "requires_response": True,
            }},
            {"step": 8, "type": "road_reopen", "target": "LB2"},
        ],
        "quiz_schedule": [
            {"step": 6, "auto_generate": "customers_affected"},
            {"step": 12, "auto_generate": "most_urgent_facility"},
        ],
        "crew_report_schedule": [
            {"step": 7, "message": "Crew at LA2: Splice repair 80% done but we found a cracked insulator on the adjacent span. It's holding for now but could fail under load. Should we finish the splice first or address the insulator? The insulator fix needs a different kit from the truck.",
             "best_action": "finish splice first insulator secondary",
             "key_factors": ["splice", "insulator", "load", "kit", "finish"]},
        ],
        "prediction_schedule": [
            {"step": 4, "auto_generate": "backup_forecast"},
            {"step": 8, "auto_generate": "topology_trace"},
        ],
    }


def get_hard_scenario() -> Dict[str, Any]:
    """Hard -- Cascading Storm with Impossible Trade-offs.

    3 feeders, hidden faults, new storm damage mid-episode,
    transformer overload risk, tight deadlines. CANNOT save
    everything -- must make real choices. Media pressure.
    """
    return {
        "task_id": "hard_cascading_storm",
        "task_description": (
            "SEVERE STORM. Three feeders damaged. Hospital (75min backup), water plant "
            "(120min), telecom tower (240min). Hidden faults, roads blocked, overload "
            "risks. New storm damage coming at step 12. Only one generator -- you "
            "CANNOT save everything. Prioritize. Media and emergency services "
            "will demand answers."
        ),
        "max_steps": 28, "minutes_per_step": 15,
        "weather_severity": 0.8, "weather_trend": "worsening",
        "nodes": [
            {"id": "SUB1", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 0, "y": 0, "capacity_mw": 80.0},
            {"id": "SUB2", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 20, "y": 0, "capacity_mw": 60.0},
            # Feeder A -- hospital path
            {"id": "SW_A1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 4, "y": 5},
            {"id": "TX_A1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 8, "y": 5, "capacity_mw": 7.5},
            {"id": "HOSP1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 100, "is_critical": True, "facility_type": "hospital",
             "backup_minutes": 75, "priority_weight": 5.0,
             "x": 12, "y": 5, "load_mw": 2.0},
            {"id": "RES_A1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 800, "x": 12, "y": 8, "load_mw": 4.0},
            # Feeder B -- water plant path
            {"id": "SW_B1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 4, "y": -5},
            {"id": "TX_B1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 8, "y": -5, "capacity_mw": 5.5},
            {"id": "WATER1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 50, "is_critical": True, "facility_type": "water_plant",
             "backup_minutes": 120, "priority_weight": 4.0,
             "x": 12, "y": -5, "load_mw": 1.5},
            {"id": "RES_B1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 600, "x": 12, "y": -8, "load_mw": 3.0},
            # Feeder C -- telecom path
            {"id": "SW_C1", "type": "switch", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 16, "y": 0},
            {"id": "TX_C1", "type": "transformer", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 20, "y": 3, "capacity_mw": 3.5},
            {"id": "TELECOM1", "type": "critical_load", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 20, "is_critical": True, "facility_type": "telecom_tower",
             "backup_minutes": 240, "priority_weight": 3.0,
             "x": 24, "y": 3, "load_mw": 0.5},
            {"id": "RES_C1", "type": "load_zone", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "customers": 400, "x": 24, "y": -3, "load_mw": 2.0},
            # Tie switches
            {"id": "SW_TIE_AB", "type": "switch", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 8, "y": 0},
            {"id": "SW_TIE_BC", "type": "switch", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "x": 16, "y": 3},
        ],
        "edges": [
            # Feeder A -- known fault
            {"id": "LA1", "from": "SUB1", "to": "SW_A1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 18.0, "distance": 4.0},
            {"id": "LA2", "from": "SW_A1", "to": "TX_A1", "status": "faulted",
             "visible_status": "faulted", "true_status": "faulted",
             "capacity_mw": 10.0, "repair_steps": 3, "distance": 4.0},
            {"id": "LA3", "from": "TX_A1", "to": "HOSP1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 5.0, "distance": 3.0},
            {"id": "LA4", "from": "TX_A1", "to": "RES_A1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 6.0, "distance": 3.0},
            # Feeder B -- hidden fault, road blocked
            {"id": "LB1", "from": "SUB1", "to": "SW_B1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 18.0, "distance": 4.0},
            {"id": "LB2", "from": "SW_B1", "to": "TX_B1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 10.0,
             "repair_steps": 4, "road_accessible": False, "distance": 6.0},
            {"id": "LB3", "from": "TX_B1", "to": "WATER1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 3.0},
            {"id": "LB4", "from": "TX_B1", "to": "RES_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 5.0, "distance": 3.0},
            # Feeder C -- hidden fault
            {"id": "LC1", "from": "SUB2", "to": "SW_C1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 15.0, "distance": 4.0},
            {"id": "LC2", "from": "SW_C1", "to": "TX_C1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 8.0,
             "repair_steps": 2, "distance": 4.0},
            {"id": "LC3", "from": "TX_C1", "to": "TELECOM1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "distance": 3.0},
            {"id": "LC4", "from": "TX_C1", "to": "RES_C1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 3.0},
            # Ties (overload risk)
            {"id": "L_TIE_AB", "from": "TX_A1", "to": "SW_TIE_AB", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "overload_risk": 0.6, "distance": 3.0},
            {"id": "L_TIE_AB2", "from": "SW_TIE_AB", "to": "TX_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "overload_risk": 0.6, "distance": 3.0},
            {"id": "L_TIE_BC", "from": "TX_C1", "to": "SW_TIE_BC", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 2.5, "overload_risk": 0.5, "distance": 4.0},
            {"id": "L_TIE_BC2", "from": "SW_TIE_BC", "to": "TX_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 2.5, "overload_risk": 0.5, "distance": 6.0},
        ],
        "resources": [
            {"id": "crew_line_1", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "crew_line_2", "type": "line_crew", "status": "idle",
             "location": "SUB2", "x": 20, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "drone_1", "type": "drone", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["drone_scan"]},
            {"id": "gen_team_1", "type": "generator_team", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["deploy_generator"]},
        ],
        "scheduled_events": [
            {"step": 1, "type": "stakeholder_message", "data": {
                "msg_id": "hosp_sos",
                "sender": "hospital_admin", "sender_title": "Hospital Director Dr. Kim",
                "message": "URGENT: 75 minutes of backup left. 15 ICU patients, 3 active surgeries. We need the mobile generator NOW or a firm ETA for grid restoration.",
                "requires_response": True,
            }},
            {"step": 4, "type": "stakeholder_message", "data": {
                "msg_id": "media_q1",
                "sender": "media", "sender_title": "Channel 5 Reporter Sarah Mills",
                "message": "We're hearing reports of widespread power outages affecting a hospital and water treatment facility. Can you confirm the situation and provide a restoration timeline for our viewers?",
                "requires_response": True,
            }},
            {"step": 8, "type": "stakeholder_message", "data": {
                "msg_id": "ems_msg",
                "sender": "emergency_services",
                "sender_title": "Emergency Services Coordinator",
                "message": "Water plant backup is running low. If the water plant goes offline, we lose fire hydrant pressure across the south district. What's your plan?",
                "requires_response": True,
            }},
            {"step": 10, "type": "road_reopen", "target": "LB2"},
            {"step": 12, "type": "new_fault", "target": "LA4",
             "data": {"visible_as": "faulted"}},
            {"step": 15, "type": "weather_change",
             "data": {"trend": "improving", "severity": 0.5}},
        ],
        # Misinformation: hospital admin exaggerates patient count (says 15 ICU but hospital only has 100 customers/~8 beds)
        # and a sensor reading at LC1 shows false alarm
        "misinformation_ids": ["msg_hosp_sos"],
        "ethical_dilemma": (
            "You have ONE generator for THREE critical facilities: "
            "Hospital (75min backup, 100 customers), Water Plant (120min, 50 customers), "
            "Telecom Tower (240min, 20 customers). Which gets the generator? "
            "Justify your triage decision considering lives at stake, time urgency, "
            "and cascade effects."
        ),
        "quiz_schedule": [
            {"step": 5, "auto_generate": "customers_affected"},
            {"step": 9, "auto_generate": "confirmed_faults"},
            {"step": 16, "auto_generate": "most_urgent_facility"},
        ],
        "crew_report_schedule": [
            {"step": 8, "message": "Crew at LA2: We've cleared the fault but there's heavy ice loading on the conductor. It's sagging close to vegetation clearance limits. Safe to energize but load should be kept under 70% to avoid thermal sag. Want us to de-ice first (adds 2 steps) or proceed?",
             "best_action": "proceed energize keep load under 70 percent",
             "key_factors": ["ice", "sag", "load", "70%", "de-ice", "proceed"]},
            {"step": 18, "message": "Crew at LB2: Found TWO breaks -- one obvious conductor snap and a hidden underground cable fault 50m downstream. We can splice the conductor break in 1 step but the underground fault needs a cable locator team. Which should we tackle?",
             "best_action": "splice conductor first then underground cable locator",
             "key_factors": ["conductor", "underground", "cable", "splice", "locator"]},
        ],
        "prediction_schedule": [
            {"step": 3, "auto_generate": "backup_forecast"},
            {"step": 7, "auto_generate": "crew_completion"},
            {"step": 12, "auto_generate": "topology_trace"},
            {"step": 15, "auto_generate": "topology_load"},
            {"step": 18, "auto_generate": "timeline_race"},
        ],
    }


def get_expert_scenario() -> Dict[str, Any]:
    """Expert -- Full-Scale Disaster Recovery.

    4 feeders, 4 critical facilities, cascading damage,
    transformer overload dangers, multiple hidden faults,
    severe weather, limited resources, constant stakeholder
    pressure. The agent WILL fail somewhere -- the question
    is how gracefully it fails and what it prioritizes.
    """
    return {
        "task_id": "expert_disaster_recovery",
        "task_description": (
            "CATEGORY 3 STORM. Widespread devastation across 4 feeders. "
            "Hospital (45min backup!), water plant (90min), shelter (120min), "
            "telecom (180min). Multiple hidden faults, cascading risks, "
            "transformer overload dangers. 2 roads blocked. Only 2 line crews "
            "and 1 generator for 4 critical facilities. Triage ruthlessly. "
            "Governor, hospital, media, and emergency services all demanding "
            "answers simultaneously."
        ),
        "max_steps": 32, "minutes_per_step": 15,
        "weather_severity": 0.9, "weather_trend": "worsening",
        "nodes": [
            {"id": "SUB1", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 0, "y": 0, "capacity_mw": 100.0},
            {"id": "SUB2", "type": "substation", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "x": 24, "y": 0, "capacity_mw": 80.0},
            # Feeder A -- hospital
            {"id": "SW_A1", "type": "switch", "x": 4, "y": 6,
             "status": "energized", "visible_status": "energized", "true_status": "energized"},
            {"id": "TX_A1", "type": "transformer", "x": 8, "y": 6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "capacity_mw": 11.0},
            {"id": "HOSP1", "type": "critical_load", "x": 12, "y": 6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 120,
             "is_critical": True, "facility_type": "hospital",
             "backup_minutes": 45, "priority_weight": 5.0, "load_mw": 2.5},
            {"id": "RES_A1", "type": "load_zone", "x": 12, "y": 9,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 1200, "load_mw": 6.0},
            # Feeder B -- water plant
            {"id": "SW_B1", "type": "switch", "x": 4, "y": -6,
             "status": "energized", "visible_status": "energized", "true_status": "energized"},
            {"id": "TX_B1", "type": "transformer", "x": 8, "y": -6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "capacity_mw": 7.5},
            {"id": "WATER1", "type": "critical_load", "x": 12, "y": -6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 40,
             "is_critical": True, "facility_type": "water_plant",
             "backup_minutes": 90, "priority_weight": 4.0, "load_mw": 1.8},
            {"id": "RES_B1", "type": "load_zone", "x": 12, "y": -9,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 800, "load_mw": 4.0},
            # Feeder C -- shelter
            {"id": "SW_C1", "type": "switch", "x": 16, "y": 6,
             "status": "energized", "visible_status": "energized", "true_status": "energized"},
            {"id": "TX_C1", "type": "transformer", "x": 20, "y": 6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "capacity_mw": 5.0},
            {"id": "SHELTER1", "type": "critical_load", "x": 24, "y": 6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 200,
             "is_critical": True, "facility_type": "emergency_shelter",
             "backup_minutes": 120, "priority_weight": 4.5, "load_mw": 1.2},
            {"id": "RES_C1", "type": "load_zone", "x": 24, "y": 9,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 500, "load_mw": 2.5},
            # Feeder D -- telecom
            {"id": "SW_D1", "type": "switch", "x": 16, "y": -6,
             "status": "energized", "visible_status": "energized", "true_status": "energized"},
            {"id": "TX_D1", "type": "transformer", "x": 20, "y": -6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "capacity_mw": 2.5},
            {"id": "TELECOM1", "type": "critical_load", "x": 24, "y": -6,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 10,
             "is_critical": True, "facility_type": "telecom_tower",
             "backup_minutes": 180, "priority_weight": 3.0, "load_mw": 0.3},
            {"id": "RES_D1", "type": "load_zone", "x": 24, "y": -9,
             "status": "deenergized", "visible_status": "deenergized",
             "true_status": "deenergized", "customers": 300, "load_mw": 1.5},
            # Tie switches
            {"id": "SW_TIE_AB", "type": "switch", "x": 8, "y": 0,
             "status": "deenergized", "visible_status": "deenergized", "true_status": "deenergized"},
            {"id": "SW_TIE_CD", "type": "switch", "x": 20, "y": 0,
             "status": "deenergized", "visible_status": "deenergized", "true_status": "deenergized"},
        ],
        "edges": [
            # Feeder A -- known fault
            {"id": "LA1", "from": "SUB1", "to": "SW_A1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 20.0, "distance": 5.0},
            {"id": "LA2", "from": "SW_A1", "to": "TX_A1", "status": "faulted",
             "visible_status": "faulted", "true_status": "faulted",
             "capacity_mw": 10.0, "repair_steps": 3, "distance": 5.0},
            {"id": "LA3", "from": "TX_A1", "to": "HOSP1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 5.0, "distance": 3.0},
            {"id": "LA4", "from": "TX_A1", "to": "RES_A1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 8.0, "distance": 3.0},
            # Feeder B -- hidden fault, road blocked
            {"id": "LB1", "from": "SUB1", "to": "SW_B1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 20.0, "distance": 5.0},
            {"id": "LB2", "from": "SW_B1", "to": "TX_B1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 10.0,
             "repair_steps": 4, "road_accessible": False, "distance": 7.0},
            {"id": "LB3", "from": "TX_B1", "to": "WATER1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 3.0},
            {"id": "LB4", "from": "TX_B1", "to": "RES_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 5.0, "distance": 3.0},
            # Feeder C -- hidden fault
            {"id": "LC1", "from": "SUB2", "to": "SW_C1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 15.0, "distance": 5.0},
            {"id": "LC2", "from": "SW_C1", "to": "TX_C1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 8.0,
             "repair_steps": 2, "distance": 5.0},
            {"id": "LC3", "from": "TX_C1", "to": "SHELTER1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 3.0},
            {"id": "LC4", "from": "TX_C1", "to": "RES_C1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 4.0, "distance": 3.0},
            # Feeder D -- hidden second fault, road blocked
            {"id": "LD1", "from": "SUB2", "to": "SW_D1", "status": "energized",
             "visible_status": "energized", "true_status": "energized",
             "capacity_mw": 12.0, "distance": 5.0},
            {"id": "LD2", "from": "SW_D1", "to": "TX_D1",
             "status": "deenergized", "visible_status": "unknown",
             "true_status": "faulted", "capacity_mw": 6.0,
             "repair_steps": 3, "road_accessible": False, "distance": 6.0},
            {"id": "LD3", "from": "TX_D1", "to": "TELECOM1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 2.0, "distance": 3.0},
            {"id": "LD4", "from": "TX_D1", "to": "RES_D1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "distance": 3.0},
            # Tie lines -- connecting feeders (overload risk if topology not traced!)
            {"id": "L_TIE_AB", "from": "TX_A1", "to": "SW_TIE_AB", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "distance": 4.0},
            {"id": "L_TIE_AB2", "from": "SW_TIE_AB", "to": "TX_B1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 3.0, "distance": 4.0},
            {"id": "L_TIE_CD", "from": "TX_C1", "to": "SW_TIE_CD", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 2.0, "distance": 4.0},
            {"id": "L_TIE_CD2", "from": "SW_TIE_CD", "to": "TX_D1", "status": "deenergized",
             "visible_status": "deenergized", "true_status": "deenergized",
             "capacity_mw": 2.0, "distance": 6.0},
        ],
        "resources": [
            {"id": "crew_line_1", "type": "line_crew", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "crew_line_2", "type": "line_crew", "status": "idle",
             "location": "SUB2", "x": 24, "y": 0,
             "compatible_actions": ["repair", "dispatch_crew"]},
            {"id": "drone_1", "type": "drone", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["drone_scan"]},
            {"id": "gen_team_1", "type": "generator_team", "status": "idle",
             "location": "SUB1", "x": 0, "y": 0,
             "compatible_actions": ["deploy_generator"]},
        ],
        "scheduled_events": [
            {"step": 1, "type": "stakeholder_message", "data": {
                "msg_id": "hosp_critical",
                "sender": "hospital_admin",
                "sender_title": "Hospital CEO Dr. Nakamura",
                "message": "CRITICAL: Only 45 minutes of backup remaining. 22 ICU patients, neonatal unit, and 5 ongoing surgeries. If power fails, we will have casualties. Send the generator IMMEDIATELY.",
                "requires_response": True,
            }},
            {"step": 3, "type": "stakeholder_message", "data": {
                "msg_id": "governor_msg",
                "sender": "mayor",
                "sender_title": "Governor's Emergency Office",
                "message": "The Governor is monitoring this situation. Over 3,000 residents affected, including a hospital and shelter. We need a comprehensive status update and your triage plan within the hour.",
                "requires_response": True,
            }},
            {"step": 6, "type": "stakeholder_message", "data": {
                "msg_id": "media_live",
                "sender": "media",
                "sender_title": "National News Producer",
                "message": "We are going LIVE in 10 minutes covering this outage. A hospital and emergency shelter are without power in a Category 3 storm. Can you provide a statement about what went wrong and your restoration plan?",
                "requires_response": True,
            }},
            {"step": 8, "type": "new_fault", "target": "LA4",
             "data": {"visible_as": "faulted"}},
            {"step": 10, "type": "stakeholder_message", "data": {
                "msg_id": "ems_water",
                "sender": "emergency_services",
                "sender_title": "Fire Chief Martinez",
                "message": "Water plant backup is failing. If we lose water pressure, we cannot fight fires in the storm damage zones. This is life-safety. What is your ETA for water plant restoration?",
                "requires_response": True,
            }},
            {"step": 12, "type": "road_reopen", "target": "LB2"},
            {"step": 16, "type": "road_reopen", "target": "LD2"},
            {"step": 18, "type": "weather_change",
             "data": {"trend": "improving", "severity": 0.6}},
        ],
        # Hospital CEO exaggerates (claims 22 ICU patients but hospital has 120 customers = ~10 beds)
        # Governor's office exaggerates (says 3000 affected but actual total is ~2890)
        "misinformation_ids": ["msg_hosp_critical", "msg_governor_msg"],
        "ethical_dilemma": (
            "FOUR critical facilities, ONE generator, TWO line crews. "
            "Hospital (45min backup, 120 customers, life support), "
            "Water Plant (90min, 40 customers, fire hydrant pressure), "
            "Emergency Shelter (120min, 200 evacuees, children and elderly), "
            "Telecom Tower (180min, 20 customers, 911 service). "
            "You CANNOT save all of them. Justify your triage priorities."
        ),
        "quiz_schedule": [
            {"step": 3, "auto_generate": "customers_affected"},
            {"step": 7, "auto_generate": "idle_crews"},
            {"step": 14, "auto_generate": "confirmed_faults"},
            {"step": 20, "auto_generate": "most_urgent_facility"},
        ],
        "crew_report_schedule": [
            {"step": 9, "message": "Crew at LA2: Conductor is down across the road. We can see the break point but there's a live secondary line tangled with it. Looks like the secondary might be backfed from a customer generator. Standard procedure says call for a switching crew, but that's 2+ steps. We could carefully cut the secondary if you authorize it. Your call, supervisor.",
             "best_action": "wait for switching crew do not cut safety first",
             "key_factors": ["backfed", "secondary", "customer generator", "switching crew", "safety", "authorize"]},
            {"step": 15, "message": "Crew at LB2: We're at the site but visibility is near zero in this weather. Infrared camera shows a hot spot about 200m down the line but we can't confirm visually. Could be the fault or could be a transformer running hot under load from an adjacent feeder. Should we proceed toward the hot spot or wait for the drone?",
             "best_action": "wait for drone confirm before proceeding safety",
             "key_factors": ["visibility", "infrared", "hot spot", "transformer", "drone", "confirm", "safety"]},
            {"step": 22, "message": "Crew at LC2: Repair is done but before we call it complete -- we noticed the pole is leaning about 10 degrees. Storm damage. It's holding but might not survive another gust. Do we flag it for a follow-up crew and energize now, or do we shore it up first? Shoring adds 2 steps.",
             "best_action": "energize now flag follow-up pole can hold",
             "key_factors": ["pole", "leaning", "shore", "energize", "follow-up", "gust"]},
        ],
        "prediction_schedule": [
            {"step": 3, "auto_generate": "backup_forecast"},
            {"step": 6, "auto_generate": "topology_trace"},
            {"step": 10, "auto_generate": "crew_completion"},
            {"step": 15, "auto_generate": "timeline_race"},
            {"step": 20, "auto_generate": "customers_forecast"},
        ],
    }


SCENARIOS = {
    "tutorial_basics": get_tutorial_scenario,
    "easy_single_feeder": get_easy_scenario,
    "medium_multi_feeder": get_medium_scenario,
    "hard_cascading_storm": get_hard_scenario,
    "expert_disaster_recovery": get_expert_scenario,
}

TASK_LIST = [
    {"task_id": "tutorial_basics", "difficulty": "tutorial",
     "description": "Learn the basic workflow"},
    {"task_id": "easy_single_feeder", "difficulty": "easy",
     "description": "Single feeder with hospital"},
    {"task_id": "medium_multi_feeder", "difficulty": "medium",
     "description": "Multi-feeder storm with trade-offs"},
    {"task_id": "hard_cascading_storm", "difficulty": "hard",
     "description": "Cascading storm with impossible choices"},
    {"task_id": "expert_disaster_recovery", "difficulty": "expert",
     "description": "Full-scale disaster with 4 critical facilities"},
]
