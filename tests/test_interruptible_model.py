"""Tests for energy_optimization.interruptible.model (T7, T8): validation of the inputs."""

import dataclasses
import math
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta, timezone

import numpy as np
import pytest

from energy_optimization.common import ConfigError, PriceInterval, PriceSeries
from energy_optimization.interruptible.model import (
    Limits,
    Load,
    LoadSnapshot,
    LoadState,
)
from energy_optimization.interruptible.model import main as showcase

NOW = datetime(2026, 10, 21, 17, 0, tzinfo=UTC)
NAIVE = datetime.fromisoformat("2026-10-21T17:00:00")
PRICES = PriceSeries((PriceInterval(NOW, NOW + timedelta(hours=1), 1.0),), NOW)
ON = LoadState.ON
OFF = LoadState.OFF


def lim(x: int, y: int, z: int, n: int = 0, m: int = 1) -> Limits:
    return Limits(
        max_off_run=x,
        window_off_budget=y,
        window_length=z,
        min_on_after_off=n,
        min_off_run=m,
    )


def field_of(error: pytest.ExceptionInfo[ConfigError]) -> str:
    return error.value.field


# --- LoadState -------------------------------------------------------------------------


def test_load_state_values_are_on_and_off() -> None:
    assert {state.name: state.value for state in LoadState} == {
        "ON": "on",
        "OFF": "off",
    }


# --- Limits ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("args", "field"),
    [
        ((0, 1, 1, 0, 1), "max_off_run"),
        ((1, 0, 1, 0, 1), "window_off_budget"),
        ((1, 1, 0, 0, 1), "window_length"),
        ((1, 1, 1, -1, 1), "min_on_after_off"),
        ((1, 1, 1, 0, 0), "min_off_run"),
        ((-5, 1, 1, 0, 1), "max_off_run"),
    ],
)
def test_limits_rejects_each_value_below_its_range(
    args: tuple[int, int, int, int, int], field: str
) -> None:
    with pytest.raises(ConfigError) as error:
        lim(*args)
    assert field_of(error) == field


def test_limits_range_checks_come_before_cross_checks() -> None:
    # Y=0 would also break M <= Y, but the range error on Y itself is reported.
    with pytest.raises(ConfigError) as error:
        Limits(1, 0, 1)
    assert field_of(error) == "window_off_budget"
    # Z=0 would also break Y <= Z.
    with pytest.raises(ConfigError) as error:
        Limits(1, 1, 0)
    assert field_of(error) == "window_length"


def test_limits_budget_above_window_names_the_budget() -> None:
    with pytest.raises(ConfigError) as error:
        lim(1, 5, 4, 0, 2)  # also M > X: Y > Z is the one reported
    assert field_of(error) == "window_off_budget"
    assert "window_length" in str(error.value)


def test_limits_min_off_above_max_off_names_min_off_run() -> None:
    with pytest.raises(ConfigError, match="max_off_run") as error:
        lim(2, 4, 4, 0, 3)
    assert field_of(error) == "min_off_run"


def test_limits_min_off_above_budget_names_min_off_run() -> None:
    with pytest.raises(ConfigError, match="window_off_budget") as error:
        lim(4, 2, 4, 0, 3)
    assert field_of(error) == "min_off_run"


@pytest.mark.parametrize("args", [(1, 1, 1, 0, 1), (3, 3, 3, 0, 3), (4, 8, 16, 2, 2)])
def test_limits_accepts_the_tightest_valid_values(args: tuple[int, ...]) -> None:
    limits = lim(*args)

    assert (
        limits.max_off_run,
        limits.window_off_budget,
        limits.window_length,
        limits.min_on_after_off,
        limits.min_off_run,
    ) == args


def test_limits_integral_floats_become_ints() -> None:
    limits = Limits(4.0, 8.0, 16.0, 2.0, 2.0)  # type: ignore[arg-type]  # floats accepted as in ev

    for value in (
        limits.max_off_run,
        limits.window_off_budget,
        limits.window_length,
        limits.min_on_after_off,
        limits.min_off_run,
    ):
        assert type(value) is int


@pytest.mark.parametrize("bad", [True, 2.5, math.nan, math.inf, "3", None])
@pytest.mark.parametrize(
    "field",
    [
        "max_off_run",
        "window_off_budget",
        "window_length",
        "min_on_after_off",
        "min_off_run",
    ],
)
def test_limits_rejects_bools_fractions_and_non_numbers(
    field: str, bad: object
) -> None:
    args: dict[str, object] = {
        "max_off_run": 4,
        "window_off_budget": 8,
        "window_length": 16,
        "min_on_after_off": 2,
        "min_off_run": 2,
    }
    args[field] = bad

    with pytest.raises(ConfigError) as error:
        Limits(**args)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == field


@pytest.mark.parametrize(
    ("args", "needed"),
    [
        ((4, 8, 16, 2, 2), 15),
        ((10, 4, 4, 0, 1), 10),
        ((1, 1, 1, 5, 1), 5),
        ((1, 1, 1, 0, 1), 1),
        ((2, 1, 10, 0, 1), 9),
        ((8, 1, 4, 0, 1), 8),
        ((2, 2, 3, 5, 1), 5),
    ],
)
def test_limits_history_needed_takes_the_largest_of_three(
    args: tuple[int, int, int, int, int], needed: int
) -> None:
    assert lim(*args).history_needed == needed


def test_limits_is_frozen() -> None:
    limits = lim(1, 1, 1)
    with pytest.raises(AttributeError):
        limits.max_off_run = 2  # type: ignore[misc]  # proving frozenness


# --- Load ------------------------------------------------------------------------------


@pytest.mark.parametrize("rebound", [0, 0.0, 0.5, 1, 1.0, 1.0000001, 1.5, 2, 2.0, -0.0])
def test_load_accepts_rebound_boundaries_as_floats(rebound: float) -> None:
    load = Load(lim(1, 1, 1), rebound)

    assert load.rebound == rebound
    assert type(load.rebound) is float


def test_load_stores_an_int_two_as_float_two() -> None:
    assert Load(lim(1, 1, 1), 2).rebound == 2.0


@pytest.mark.parametrize(
    "rebound",
    [
        -1e-12,
        -1,
        2.0000001,
        3,
        math.nan,
        math.inf,
        -math.inf,
        True,
        False,
        None,
        "0.5",
        "2",
        [1],
        b"1",
    ],
)
def test_load_rejects_rebound_outside_zero_to_two(rebound: object) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), rebound)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == "rebound"
    assert isinstance(error.value, ValueError)


@pytest.mark.parametrize(
    ("rebound", "shown"),
    [(-1, "-1.0"), (-1e-12, "-1e-12"), (2.0000001, "2.0000001"), (3, "3.0")],
)
def test_load_rebound_out_of_range_message_names_the_bound(
    rebound: float, shown: str
) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), rebound)
    assert str(error.value) == f"rebound: must be within 0..2, got {shown}"
    assert "0..1" not in str(error.value)


@pytest.mark.parametrize(
    "rebound", [math.nan, math.inf, -math.inf, True, None, "0.5", [1.0]]
)
def test_load_rebound_non_numbers_get_no_range_message(rebound: object) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), rebound)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == "rebound"
    assert "must be within 0..2" not in str(error.value)


def test_load_rebound_numpy_floats() -> None:
    import numpy as np

    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), np.float64(2.5))
    assert str(error.value) == "rebound: must be within 0..2, got 2.5"
    assert Load(lim(1, 1, 1), np.float64(2.0)).rebound == 2.0


def test_load_checks_limits_before_a_bad_rebound() -> None:
    with pytest.raises(ConfigError) as error:
        Load("x", 3)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == "limits"


def test_load_checks_a_bad_rebound_before_later_fields() -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), 3, min_saving_percent=-1, power_kw=0)
    assert field_of(error) == "rebound"


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [({"min_saving_percent": -1}, "min_saving_percent"), ({"power_kw": 0}, "power_kw")],
)
def test_load_valid_rebound_two_still_reports_later_fields(
    kwargs: dict[str, float], field: str
) -> None:
    with pytest.raises(ConfigError) as error:
        Load(
            lim(1, 1, 1),
            2,
            min_saving_percent=kwargs.get("min_saving_percent", 0.0),
            power_kw=kwargs.get("power_kw"),
        )
    assert field_of(error) == field


def test_load_stays_frozen_with_an_unchanged_signature() -> None:
    import dataclasses
    import inspect

    import energy_optimization.interruptible as package

    load = Load(lim(1, 1, 1), 2)

    with pytest.raises(dataclasses.FrozenInstanceError):
        load.rebound = 1.0  # type: ignore[misc]  # proving frozenness
    assert package.Load is Load
    parameters = inspect.signature(Load).parameters
    assert list(parameters) == [
        "limits",
        "rebound",
        "min_saving_percent",
        "power_kw",
        "allow_off_at_negative_price",
    ]
    assert parameters["allow_off_at_negative_price"].default is True
    assert parameters["min_saving_percent"].default == 0.0
    assert parameters["power_kw"].default is None


def test_rebound_widening_does_not_leak_into_common_or_ev() -> None:
    from energy_optimization.common import check_number
    from energy_optimization.ev.model import Settings

    assert check_number("rebound", 2, "") == 2.0
    with pytest.raises(ConfigError) as error:
        Settings(
            phase_budget=16.0,
            phase_threshold=1.0,
            fallback_current=6,
            timezone="UTC",
            waiting_premium_per_hour=1.5,
        )
    assert field_of(error) == "waiting_premium_per_hour"


@pytest.mark.parametrize("percent", [0, 0.0, 12.5, 1e6])
def test_load_accepts_minimum_saving_percent(percent: float) -> None:
    assert (
        Load(lim(1, 1, 1), 0.5, min_saving_percent=percent).min_saving_percent
        == percent
    )


@pytest.mark.parametrize(
    "percent", [-0.001, -1e-9, math.inf, -math.inf, math.nan, True, "5"]
)
def test_load_rejects_bad_minimum_saving_percent(percent: object) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), 0.5, min_saving_percent=percent)  # type: ignore[arg-type]  # malformed
    assert field_of(error) == "min_saving_percent"


def test_load_power_kw_defaults_to_none_and_accepts_small_and_int_values() -> None:
    assert Load(lim(1, 1, 1), 0.5).power_kw is None
    assert Load(lim(1, 1, 1), 0.5, power_kw=1e-9).power_kw == 1e-9
    power = Load(lim(1, 1, 1), 0.5, power_kw=2).power_kw
    assert power == 2.0
    assert type(power) is float


@pytest.mark.parametrize("power", [0, 0.0, -1.0, math.nan, math.inf, True, "1"])
def test_load_rejects_bad_power(power: object) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), 0.5, power_kw=power)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == "power_kw"


def test_load_rejects_limits_that_are_not_limits() -> None:
    with pytest.raises(ConfigError) as error:
        Load(None, 0.5)  # type: ignore[arg-type]  # deliberately malformed
    assert field_of(error) == "limits"


# --- LoadSnapshot ----------------------------------------------------------------------


def snapshot(**overrides: object) -> LoadSnapshot:
    args: dict[str, object] = {
        "now": NOW,
        "load": Load(lim(2, 2, 4), 0.5),
        "prices": PRICES,
    }
    args.update(overrides)
    return LoadSnapshot(**args)  # type: ignore[arg-type]  # the tests pass malformed values


def test_snapshot_defaults_are_empty_history_and_no_override() -> None:
    result = snapshot()

    assert result.history == ()
    assert result.force_on is False


def test_snapshot_normalises_list_and_generator_history_to_a_tuple() -> None:
    source = [ON, OFF]

    from_list = snapshot(history=source)
    from_generator = snapshot(history=(state for state in source))

    assert from_list.history == (ON, OFF)
    assert from_generator.history == (ON, OFF)
    assert isinstance(from_list.history, tuple)
    assert source == [ON, OFF]


def test_snapshot_rejects_plain_strings_as_history_entries_naming_the_index() -> None:
    with pytest.raises(ConfigError, match="entry 0") as first:
        snapshot(history=("on",))
    with pytest.raises(ConfigError, match="entry 1") as second:
        snapshot(history=(ON, "off"))
    assert field_of(first) == field_of(second) == "history"


def test_snapshot_rejects_a_string_as_history() -> None:
    with pytest.raises(ConfigError) as error:
        snapshot(history="off")
    assert field_of(error) == "history"


@pytest.mark.parametrize("history", [{OFF}, frozenset({ON, OFF}), {0: OFF}, 5, None])
def test_snapshot_rejects_unordered_or_non_iterable_history(history: object) -> None:
    with pytest.raises(ConfigError) as error:
        snapshot(history=history)
    assert field_of(error) == "history"


def test_snapshot_accepts_an_iterator_history() -> None:
    iterator: Iterator[LoadState] = iter([OFF, OFF])

    assert snapshot(history=iterator).history == (OFF, OFF)


@pytest.mark.parametrize("force_on", [1, 0, None, "yes"])
def test_snapshot_force_on_must_be_a_bool(force_on: object) -> None:
    with pytest.raises(ConfigError) as error:
        snapshot(force_on=force_on)
    assert field_of(error) == "force_on"


def test_snapshot_rejects_a_naive_now() -> None:
    with pytest.raises(ConfigError) as error:
        snapshot(now=NAIVE)
    assert field_of(error) == "now"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("load", None),
        ("prices", None),
        ("prices", []),
        ("prices", PRICES.intervals),
        ("load", lim(1, 1, 1)),
    ],
)
def test_snapshot_rejects_wrong_types_for_load_and_prices(
    field: str, value: object
) -> None:
    with pytest.raises(ConfigError) as error:
        snapshot(**{field: value})
    assert field_of(error) == field


def test_snapshot_accepts_an_odd_offset_now() -> None:
    offset = timezone(timedelta(hours=5, minutes=45))

    assert snapshot(
        now=datetime(2026, 10, 21, 22, 52, tzinfo=offset)
    ).now.utcoffset() == timedelta(hours=5, minutes=45)


def test_prices_off_the_quarter_grid_are_refused_where_they_are_built() -> None:
    with pytest.raises(ConfigError) as error:
        PriceInterval(NOW, NOW + timedelta(minutes=10), 1.0)
    assert field_of(error) == "end"


def test_showcase_runs(capsys: pytest.CaptureFixture[str]) -> None:
    showcase()

    out = capsys.readouterr().out
    assert "look-back: 15 quarters" in out
    assert "field=min_off_run" in out


# --- allow_off_at_negative_price -------------------------------------------------------


def test_load_option_defaults_to_a_real_true() -> None:
    load = Load(lim(1, 1, 1), 1.0)

    assert load.allow_off_at_negative_price is True


def test_load_option_is_the_last_field_in_a_pinned_list() -> None:
    names = [f.name for f in dataclasses.fields(Load)]

    assert names == [
        "limits",
        "rebound",
        "min_saving_percent",
        "power_kw",
        "allow_off_at_negative_price",
    ]


def test_load_option_false_is_stored_positionally() -> None:
    load = Load(lim(1, 1, 1), 1.0, 0.0, None, False)

    assert load.allow_off_at_negative_price is False


@pytest.mark.parametrize("value", [True, False])
def test_load_option_keyword_value_is_stored_as_given(value: bool) -> None:
    load = Load(lim(1, 1, 1), 1.0, allow_off_at_negative_price=value)

    assert load.allow_off_at_negative_price is value


@pytest.mark.parametrize("value", [1, 0, None, "yes", 1.0, np.True_, "", []])
def test_load_option_refuses_non_bools_naming_the_field(value: object) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), 1.0, allow_off_at_negative_price=value)  # type: ignore[arg-type]  # proving the refusal

    assert field_of(error) == "allow_off_at_negative_price"
    assert "allow_off_at_negative_price" in str(error.value)


@pytest.mark.parametrize(
    ("kwargs", "field"),
    [
        ({"rebound": 3, "allow_off_at_negative_price": 1}, "rebound"),
        (
            {"rebound": 1.0, "power_kw": -1.0, "allow_off_at_negative_price": None},
            "power_kw",
        ),
        (
            {
                "rebound": 1.0,
                "min_saving_percent": -1,
                "allow_off_at_negative_price": "x",
            },
            "min_saving_percent",
        ),
    ],
)
def test_load_option_is_checked_after_every_other_field(
    kwargs: dict[str, object], field: str
) -> None:
    with pytest.raises(ConfigError) as error:
        Load(lim(1, 1, 1), **kwargs)  # type: ignore[arg-type]  # proving check order

    assert field_of(error) == field


def test_load_option_is_frozen() -> None:
    load = Load(lim(1, 1, 1), 1.0)

    with pytest.raises(dataclasses.FrozenInstanceError):
        load.allow_off_at_negative_price = False  # type: ignore[misc]  # proving frozenness


def test_load_option_is_carried_by_the_public_package() -> None:
    import energy_optimization.common as common
    import energy_optimization.interruptible as package

    load = package.Load(package.Limits(1, 1, 1), 1.0, allow_off_at_negative_price=False)

    assert load.allow_off_at_negative_price is False
    with pytest.raises(common.ConfigError):
        package.Load(package.Limits(1, 1, 1), 1.0, allow_off_at_negative_price=1)  # type: ignore[arg-type]  # proving the refusal
