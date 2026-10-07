"""Unit tests for the Franchise Lineage Domain Registry (Sprint 6.3)."""
import pytest
from pydantic import ValidationError

from bot.analytics.rules.franchise_lineage import FranchiseLineageRegistry, TeamEraIdentityDTO


def test_team_era_identity_dto_immutability():
    """Verify that TeamEraIdentityDTO is strictly frozen and immutable."""
    dto = TeamEraIdentityDTO(
        team_id=1610612760,
        season="1995-96",
        team_name="Seattle SuperSonics",
        abbreviation="SEA",
        city="Seattle",
    )
    assert dto.team_id == 1610612760
    assert dto.abbreviation == "SEA"
    assert dto.team_name == "Seattle SuperSonics"

    with pytest.raises(ValidationError):
        dto.abbreviation = "OKC"  # type: ignore[misc]


def test_lineage_seattle_supersonics_vs_okc_thunder():
    """Verify historical resolution for Seattle SuperSonics (team_id=1610612760)."""
    # 1995-96 season: Payton & Kemp era in Seattle
    sonics_96 = FranchiseLineageRegistry.get_team_identity(1610612760, "1995-96")
    assert sonics_96.team_name == "Seattle SuperSonics"
    assert sonics_96.abbreviation == "SEA"
    assert sonics_96.city == "Seattle"

    # 2007-08 season: Kevin Durant rookie year in Seattle
    sonics_08 = FranchiseLineageRegistry.get_team_identity(1610612760, "2007-08")
    assert sonics_08.team_name == "Seattle SuperSonics"
    assert sonics_08.abbreviation == "SEA"

    # 2008-09 season: Relocation to Oklahoma City
    okc_09 = FranchiseLineageRegistry.get_team_identity(1610612760, "2008-09")
    assert okc_09.team_name == "Oklahoma City Thunder"
    assert okc_09.abbreviation == "OKC"
    assert okc_09.city == "Oklahoma City"

    # 2013-14 season: Durant MVP era in OKC
    okc_14 = FranchiseLineageRegistry.get_team_identity(1610612760, "2013-14")
    assert okc_14.team_name == "Oklahoma City Thunder"
    assert okc_14.abbreviation == "OKC"


def test_lineage_new_jersey_nets_vs_brooklyn_nets():
    """Verify historical resolution for Nets (team_id=1610612751)."""
    # 2002-03 season: Jason Kidd Finals run in New Jersey
    njn_03 = FranchiseLineageRegistry.get_team_identity(1610612751, "2002-03")
    assert njn_03.team_name == "New Jersey Nets"
    assert njn_03.abbreviation == "NJN"
    assert njn_03.city == "New Jersey"

    # 2011-12 season: Final year in NJ
    njn_12 = FranchiseLineageRegistry.get_team_identity(1610612751, "2011-12")
    assert njn_12.team_name == "New Jersey Nets"
    assert njn_12.abbreviation == "NJN"

    # 2012-13 season: Move to Barclays Center, Brooklyn
    bkn_13 = FranchiseLineageRegistry.get_team_identity(1610612751, "2012-13")
    assert bkn_13.team_name == "Brooklyn Nets"
    assert bkn_13.abbreviation == "BKN"
    assert bkn_13.city == "Brooklyn"

    # 2020-21 season: Big 3 era in Brooklyn
    bkn_21 = FranchiseLineageRegistry.get_team_identity(1610612751, "2020-21")
    assert bkn_21.team_name == "Brooklyn Nets"
    assert bkn_21.abbreviation == "BKN"


def test_lineage_vancouver_grizzlies_vs_memphis_grizzlies():
    """Verify historical resolution for Grizzlies (team_id=1610612763)."""
    # 1998-99 season: In Vancouver
    van_99 = FranchiseLineageRegistry.get_team_identity(1610612763, "1998-99")
    assert van_99.team_name == "Vancouver Grizzlies"
    assert van_99.abbreviation == "VAN"
    assert van_99.city == "Vancouver"

    # 2000-01 season: Final year in Vancouver
    van_01 = FranchiseLineageRegistry.get_team_identity(1610612763, "2000-01")
    assert van_01.team_name == "Vancouver Grizzlies"
    assert van_01.abbreviation == "VAN"

    # 2001-02 season: Move to Memphis
    mem_02 = FranchiseLineageRegistry.get_team_identity(1610612763, "2001-02")
    assert mem_02.team_name == "Memphis Grizzlies"
    assert mem_02.abbreviation == "MEM"
    assert mem_02.city == "Memphis"

    # 2014-15 season: Grit and Grind era
    mem_15 = FranchiseLineageRegistry.get_team_identity(1610612763, "2014-15")
    assert mem_15.team_name == "Memphis Grizzlies"
    assert mem_15.abbreviation == "MEM"


def test_lineage_warriors_san_francisco_vs_golden_state():
    """Verify historical resolution for Warriors (team_id=1610612744)."""
    # 1966-67 season: Rick Barry in San Francisco
    sf_67 = FranchiseLineageRegistry.get_team_identity(1610612744, "1966-67")
    assert sf_67.team_name == "San Francisco Warriors"
    assert sf_67.abbreviation == "SFW"
    assert sf_67.city == "San Francisco"

    # 1974-75 season: Golden State championship year
    gsw_75 = FranchiseLineageRegistry.get_team_identity(1610612744, "1974-75")
    assert gsw_75.team_name == "Golden State Warriors"
    assert gsw_75.abbreviation == "GSW"

    # 2015-16 season: 73-9 Golden State
    gsw_16 = FranchiseLineageRegistry.get_team_identity(1610612744, "2015-16")
    assert gsw_16.team_name == "Golden State Warriors"
    assert gsw_16.abbreviation == "GSW"


def test_lineage_jazz_new_orleans_vs_utah():
    """Verify historical resolution for Jazz (team_id=1610612762)."""
    # 1976-77 season: Pistol Pete Maravich in New Orleans
    noj_77 = FranchiseLineageRegistry.get_team_identity(1610612762, "1976-77")
    assert noj_77.team_name == "New Orleans Jazz"
    assert noj_77.abbreviation == "NOJ"
    assert noj_77.city == "New Orleans"

    # 1996-97 season: Stockton & Malone in Utah
    uta_97 = FranchiseLineageRegistry.get_team_identity(1610612762, "1996-97")
    assert uta_97.team_name == "Utah Jazz"
    assert uta_97.abbreviation == "UTA"
    assert uta_97.city == "Utah"


def test_lineage_clippers_three_city_lineage():
    """Verify historical resolution for Clippers (team_id=1610612746): BUF -> SDC -> LAC."""
    # Buffalo Braves era
    buf_74 = FranchiseLineageRegistry.get_team_identity(1610612746, "1974-75")
    assert buf_74.team_name == "Buffalo Braves"
    assert buf_74.abbreviation == "BUF"
    assert buf_74.city == "Buffalo"

    # San Diego Clippers era
    sdc_81 = FranchiseLineageRegistry.get_team_identity(1610612746, "1980-81")
    assert sdc_81.team_name == "San Diego Clippers"
    assert sdc_81.abbreviation == "SDC"
    assert sdc_81.city == "San Diego"

    # Los Angeles Clippers era
    lac_21 = FranchiseLineageRegistry.get_team_identity(1610612746, "2020-21")
    assert lac_21.team_name == "Los Angeles Clippers"
    assert lac_21.abbreviation == "LAC"
    assert lac_21.city == "Los Angeles"


def test_lineage_wizards_bullets_lineage():
    """Verify historical resolution for Washington (team_id=1610612764)."""
    # 1977-78 season: Washington Bullets championship
    wsb_78 = FranchiseLineageRegistry.get_team_identity(1610612764, "1977-78")
    assert wsb_78.team_name == "Washington Bullets"
    assert wsb_78.abbreviation == "WSB"

    # 2001-02 season: Michael Jordan Wizards era
    was_02 = FranchiseLineageRegistry.get_team_identity(1610612764, "2001-02")
    assert was_02.team_name == "Washington Wizards"
    assert was_02.abbreviation == "WAS"


def test_lineage_fallback_without_season(monkeypatch):
    """Verify fallback to modern team identity when season is None."""
    monkeypatch.setattr("bot.analytics.rules.franchise_lineage.current_season", lambda: "2027-28")
    ident = FranchiseLineageRegistry.get_team_identity(1610612760, None)
    assert ident.team_name == "Oklahoma City Thunder"
    assert ident.abbreviation == "OKC"
    assert ident.season == "2027-28"


def test_lineage_stable_franchise_across_decades():
    """Verify teams without relocations (e.g. Chicago Bulls, Boston Celtics)."""
    bulls_96 = FranchiseLineageRegistry.get_team_identity(1610612741, "1995-96")
    assert bulls_96.team_name == "Chicago Bulls"
    assert bulls_96.abbreviation == "CHI"

    celtics_86 = FranchiseLineageRegistry.get_team_identity(1610612738, "1985-86")
    assert celtics_86.team_name == "Boston Celtics"
    assert celtics_86.abbreviation == "BOS"


def test_lineage_unknown_team_id():
    """Verify fallback for completely unknown team ID."""
    ident = FranchiseLineageRegistry.get_team_identity(99999999, "1995-96")
    assert ident.team_id == 99999999
    assert ident.abbreviation == "NBA"
    assert ident.team_name == "Team 99999999"


def test_get_team_id_by_historical_and_modern_names():
    """Verify that FranchiseLineageRegistry maps historical names to modern team IDs."""
    # Historical names
    assert FranchiseLineageRegistry.get_team_id_by_name("Seattle SuperSonics") == 1610612760
    assert FranchiseLineageRegistry.get_team_id_by_name("Sonics") == 1610612760
    assert FranchiseLineageRegistry.get_team_id_by_name("Vancouver Grizzlies") == 1610612763
    assert FranchiseLineageRegistry.get_team_id_by_name("New Jersey Nets") == 1610612751
    assert FranchiseLineageRegistry.get_team_id_by_name("San Francisco Warriors") == 1610612744
    assert FranchiseLineageRegistry.get_team_id_by_name("New Orleans Jazz") == 1610612762
    assert FranchiseLineageRegistry.get_team_id_by_name("Buffalo Braves") == 1610612746
    assert FranchiseLineageRegistry.get_team_id_by_name("Washington Bullets") == 1610612764

    # Modern names
    assert FranchiseLineageRegistry.get_team_id_by_name("Oklahoma City Thunder") == 1610612760
    assert FranchiseLineageRegistry.get_team_id_by_name("Thunder") == 1610612760
    assert FranchiseLineageRegistry.get_team_id_by_name("Brooklyn Nets") == 1610612751
    assert FranchiseLineageRegistry.get_team_id_by_name("Chicago Bulls") == 1610612741
    assert FranchiseLineageRegistry.get_team_id_by_name("Boston Celtics") == 1610612738
    assert FranchiseLineageRegistry.get_team_id_by_name("Los Angeles Lakers") == 1610612747

    # Case-insensitivity & unknown
    assert FranchiseLineageRegistry.get_team_id_by_name("seattle supersonics") == 1610612760
    assert FranchiseLineageRegistry.get_team_id_by_name("Nonexistent FC") is None
