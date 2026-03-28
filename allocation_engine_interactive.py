# -*- coding: utf-8 -*-
import json
from copy import deepcopy

CONFIG = {
    "metadata": {
        "title": "Allocation Engine - Interactive Single File",
        "language": "fa"
    },
    "period_order": ["میان", "اوج", "کم"],
    "parameters": {
        "days_in_period": 29,
        "hours_by_period": {
            "میان": 12,
            "اوج": 4,
            "کم": 8
        },
        "rates": {
            "bar_paye": 170,
            "bors": {
                "میان": 220,
                "اوج": 250,
                "کم": 200
            },
            "edare_bargh_supply": 450,
            "bestankari": 150
        },
        "credit_share": 0.75,
        "bar_paye_acceptance_threshold": 0.05
    },
    "rules": {
        "bar_paye": {
            "selection_rule": "بار پایه برابر بیشترین توان بین سه بازه است.",
            "mandatory_condition": "تأمین اداره برق باید صفر باشد.",
            "acceptance_rule": "اگر نسبت بستانکاری نهایی به مصرف کل کمتر از یا مساوی 5 درصد باشد، بار پایه قابل قبول است."
        },
        "bar_tafkiki": {
            "base_must_be_one_of_periods": True,
            "allowed_base_candidates": ["میان", "اوج", "کم"],
            "mandatory_condition": "در بار تفکیکی نیز تأمین اداره برق باید صفر باشد.",
            "objective": "کمترین هزینه ریالی مشتری",
            "side_indicator": "بستانکاری فقط شاخص جانبی است."
        }
    }
}

PERIODS = CONFIG["period_order"]


def calc_energy(power_kw, hours, days):
    return power_kw * hours * days


def total_consumption_kwh(powers, hours_by_period, days):
    return sum(calc_energy(powers[p], hours_by_period[p], days) for p in PERIODS)


def get_runtime(case_input):
    params = deepcopy(CONFIG["parameters"])

    if "days_in_period" in case_input:
        params["days_in_period"] = case_input["days_in_period"]

    if "hours_by_period" in case_input:
        params["hours_by_period"] = case_input["hours_by_period"]

    if "rates" in case_input:
        case_rates = case_input["rates"]
        if "bar_paye" in case_rates:
            params["rates"]["bar_paye"] = case_rates["bar_paye"]
        if "edare_bargh_supply" in case_rates:
            params["rates"]["edare_bargh_supply"] = case_rates["edare_bargh_supply"]
        if "bestankari" in case_rates:
            params["rates"]["bestankari"] = case_rates["bestankari"]
        if "bors" in case_rates:
            for p in PERIODS:
                if p in case_rates["bors"]:
                    params["rates"]["bors"][p] = case_rates["bors"][p]

    if "credit_share" in case_input:
        params["credit_share"] = case_input["credit_share"]

    if "bar_paye_acceptance_threshold" in case_input:
        params["bar_paye_acceptance_threshold"] = case_input["bar_paye_acceptance_threshold"]

    return params


def evaluate_bar_paye(case_input, runtime):
    powers = case_input["power_by_period"]
    hours = runtime["hours_by_period"]
    days = runtime["days_in_period"]
    rates = runtime["rates"]
    credit_share = runtime["credit_share"]
    threshold = runtime["bar_paye_acceptance_threshold"]

    base_value = max(powers[p] for p in PERIODS)
    base_period = max(PERIODS, key=lambda p: powers[p])

    surplus_power_by_period = {}
    surplus_energy_by_period = {}

    for p in PERIODS:
        surplus_power = max(base_value - powers[p], 0)
        surplus_energy = calc_energy(surplus_power, hours[p], days)
        surplus_power_by_period[p] = surplus_power
        surplus_energy_by_period[p] = surplus_energy

    total_surplus = sum(surplus_energy_by_period.values())
    final_credit_energy = credit_share * total_surplus
    credit_amount_toman = final_credit_energy * rates["bestankari"]

    total_consumption = total_consumption_kwh(powers, hours, days)
    ratio = final_credit_energy / total_consumption if total_consumption else 0

    base_energy = calc_energy(base_value, sum(hours[p] for p in PERIODS), days)
    base_cost_toman = base_energy * rates["bar_paye"]

    accepted = ratio <= threshold

    return {
        "type": "بار پایه" if accepted else "نیاز به بار تفکیکی دارد",
        "accepted": accepted,
        "base_value_kw": base_value,
        "base_period_reference": base_period,
        "base_energy_kwh": base_energy,
        "base_cost_toman": base_cost_toman,
        "surplus_power_by_period_kw": surplus_power_by_period,
        "surplus_energy_by_period_kwh": surplus_energy_by_period,
        "total_surplus_energy_kwh": total_surplus,
        "final_credit_energy_kwh": final_credit_energy,
        "credit_amount_toman": credit_amount_toman,
        "credit_amount_rial": credit_amount_toman * 10,
        "total_consumption_kwh": total_consumption,
        "acceptance_ratio": ratio,
        "acceptance_threshold": threshold,
        "edare_bargh_supply_energy_total_kwh": 0
    }


def evaluate_tafkiki_scenario(case_input, runtime, base_period):
    powers = case_input["power_by_period"]
    hours = runtime["hours_by_period"]
    days = runtime["days_in_period"]
    rates = runtime["rates"]
    credit_share = runtime["credit_share"]

    base_value = powers[base_period]

    base_energy = calc_energy(base_value, sum(hours[p] for p in PERIODS), days)
    base_cost_toman = base_energy * rates["bar_paye"]

    market_power_by_period = {}
    market_energy_by_period = {}
    market_cost_by_period_toman = {}
    surplus_power_by_period = {}
    surplus_energy_by_period = {}

    for p in PERIODS:
        market_power = max(powers[p] - base_value, 0)
        surplus_power = max(base_value - powers[p], 0)

        market_energy = calc_energy(market_power, hours[p], days)
        surplus_energy = calc_energy(surplus_power, hours[p], days)

        market_power_by_period[p] = market_power
        market_energy_by_period[p] = market_energy
        market_cost_by_period_toman[p] = market_energy * rates["bors"][p]

        surplus_power_by_period[p] = surplus_power
        surplus_energy_by_period[p] = surplus_energy

    market_energy_total = sum(market_energy_by_period.values())
    market_cost_total_toman = sum(market_cost_by_period_toman.values())
    total_cost_toman = base_cost_toman + market_cost_total_toman

    total_surplus = sum(surplus_energy_by_period.values())
    final_credit_energy = credit_share * total_surplus
    credit_amount_toman = final_credit_energy * rates["bestankari"]

    return {
        "type": "بار تفکیکی",
        "base_value_kw": base_value,
        "base_period_reference": base_period,
        "base_energy_kwh": base_energy,
        "base_cost_toman": base_cost_toman,
        "market_power_by_period_kw": market_power_by_period,
        "market_energy_by_period_kwh": market_energy_by_period,
        "market_cost_by_period_toman": market_cost_by_period_toman,
        "market_energy_total_kwh": market_energy_total,
        "market_cost_total_toman": market_cost_total_toman,
        "total_cost_toman": total_cost_toman,
        "total_cost_rial": total_cost_toman * 10,
        "surplus_power_by_period_kw": surplus_power_by_period,
        "surplus_energy_by_period_kwh": surplus_energy_by_period,
        "total_surplus_energy_kwh": total_surplus,
        "final_credit_energy_kwh": final_credit_energy,
        "credit_amount_toman": credit_amount_toman,
        "credit_amount_rial": credit_amount_toman * 10,
        "edare_bargh_supply_energy_total_kwh": 0
    }


def evaluate_best_tafkiki(case_input, runtime):
    scenarios = []
    for base_period in CONFIG["rules"]["bar_tafkiki"]["allowed_base_candidates"]:
        scenarios.append(evaluate_tafkiki_scenario(case_input, runtime, base_period))
    best = min(scenarios, key=lambda x: x["total_cost_toman"])
    return {
        "best_scenario": best,
        "all_scenarios": scenarios
    }


def decide(case_input):
    runtime = get_runtime(case_input)
    bar_paye_result = evaluate_bar_paye(case_input, runtime)
    tafkiki_result = evaluate_best_tafkiki(case_input, runtime)

    if bar_paye_result["accepted"]:
        final = {
            "selected_type": "بار پایه",
            "selected_result": bar_paye_result,
            "reason": "نسبت بستانکاری نهایی به مصرف کل کمتر از یا مساوی آستانه مجاز است."
        }
    else:
        final = {
            "selected_type": "بار تفکیکی",
            "selected_result": tafkiki_result["best_scenario"],
            "reason": "بار پایه مردود شد؛ بهترین سناریوی تفکیکی با کمترین هزینه ریالی انتخاب شد."
        }

    return {
        "config": CONFIG,
        "case_input": case_input,
        "runtime": runtime,
        "bar_paye_evaluation": bar_paye_result,
        "bar_tafkiki_evaluation": tafkiki_result,
        "final_decision": final
    }


def print_summary(result):
    final = result["final_decision"]
    print("\n==============================")
    print("نوع تخصیص نهایی:", final["selected_type"])
    print("==============================")

    if final["selected_type"] == "بار پایه":
        bp = final["selected_result"]
        print("بار پایه:", bp["base_value_kw"], "کیلووات")
        print("بازه مرجع:", bp["base_period_reference"])
        print("بستانکاری نهایی:", bp["final_credit_energy_kwh"], "کیلووات‌ساعت")
        print("مبلغ بستانکاری:", bp["credit_amount_toman"], "تومان")
        print("نسبت بستانکاری:", round(bp["acceptance_ratio"] * 100, 2), "درصد")
    else:
        tf = final["selected_result"]
        print(f"پایه تفکیکی: {tf['base_value_kw']} کیلووات ({tf['base_period_reference']})")
        print("هزینه کل:", tf["total_cost_toman"], "تومان")
        print("بستانکاری جانبی:", tf["credit_amount_toman"], "تومان")
        print("بورس هر بازه:")
        for p in PERIODS:
            print(f"  {p}: {tf['market_power_by_period_kw'][p]} کیلووات")

    print("==============================\n")


def ask_float(prompt, default=None):
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return float(default)
        try:
            return float(raw)
        except ValueError:
            print("عدد معتبر وارد کن.")


def ask_yes_no(prompt, default="n"):
    raw = input(prompt).strip().lower()
    if raw == "":
        raw = default.lower()
    return raw in ["y", "yes", "بله", "بلی"]


def build_case_input_from_user():
    print("ورود اطلاعات پرونده")
    print("ترتیب بازه‌ها: میان، اوج، کم\n")

    powers = {
        "میان": ask_float("توان میان: "),
        "اوج": ask_float("توان اوج: "),
        "کم": ask_float("توان کم: ")
    }

    case_input = {
        "customer_id": "interactive-case",
        "power_by_period": powers
    }

    use_custom_days = ask_yes_no("تعداد روز را تغییر می‌دهی؟ (y/n) [n]: ", "n")
    if use_custom_days:
        case_input["days_in_period"] = ask_float("تعداد روز: ")

    use_custom_hours = ask_yes_no("ساعت بازه‌ها را تغییر می‌دهی؟ (y/n) [n]: ", "n")
    if use_custom_hours:
        case_input["hours_by_period"] = {
            "میان": ask_float("ساعت میان: "),
            "اوج": ask_float("ساعت اوج: "),
            "کم": ask_float("ساعت کم: ")
        }

    use_custom_rates = ask_yes_no("نرخ‌ها را تغییر می‌دهی؟ (y/n) [n]: ", "n")
    if use_custom_rates:
        case_input["rates"] = {
            "bar_paye": ask_float("نرخ بار پایه: "),
            "bors": {
                "میان": ask_float("نرخ بورس میان: "),
                "اوج": ask_float("نرخ بورس اوج: "),
                "کم": ask_float("نرخ بورس کم: ")
            },
            "edare_bargh_supply": ask_float("نرخ تامین اداره برق: ", 450),
            "bestankari": ask_float("نرخ بستانکاری: ", 150)
        }

    use_custom_credit_share = ask_yes_no("ضریب بستانکاری را تغییر می‌دهی؟ (y/n) [n]: ", "n")
    if use_custom_credit_share:
        case_input["credit_share"] = ask_float("ضریب بستانکاری (مثلاً 0.75): ")

    use_custom_threshold = ask_yes_no("آستانه پذیرش بار پایه را تغییر می‌دهی؟ (y/n) [n]: ", "n")
    if use_custom_threshold:
        case_input["bar_paye_acceptance_threshold"] = ask_float("آستانه (مثلاً 0.05): ")

    return case_input


if __name__ == "__main__":
    case_input = build_case_input_from_user()
    result = decide(case_input)

    print_summary(result)

    save = ask_yes_no("خروجی JSON ذخیره شود؟ (y/n) [y]: ", "y")
    if save:
        output_path = input("نام فایل خروجی [result.json]: ").strip() or "result.json"
        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print("فایل ذخیره شد:", output_path)

    print("\n--- JSON RESULT ---")
    print(json.dumps(result, ensure_ascii=False, indent=2))
