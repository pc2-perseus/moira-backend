import pytest

from tests.services.jwt.helper import multi_nbs_headers


@pytest.mark.parametrize(
    "code,grants,providers",
    [
        ("01", ["01", "02"], ["01", "02"]),
        ("01", ["01", "03"], ["01"]),
        ("01", ["01", "99"], ["01"]),
        ("01", [], []),
        ("02", ["01", "02", "03"], ["03"]),
    ],
)
def test_providers_intersect_grants_with_site_links(
    client, data, code, grants, providers
):
    response = client.get(
        "/betreiberstandorte",
        headers=multi_nbs_headers({code: grants}),
        params={"nbs_id": data[f"nbs_{code}"]},
    )
    assert response.status_code == 200
    assert [provider["id"] for provider in response.json()["betreiberstandorte"]] == [
        data[f"bs_{provider}"] for provider in providers
    ]
