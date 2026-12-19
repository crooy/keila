defmodule KeilaWeb.LogFilterTest do
  use ExUnit.Case, async: true

  test "request logs hide private fields" do
    params = %{
      "contact" => %{"email" => "a@b.c", "data" => %{"x" => 1}, "first_name" => "A"},
      "token" => "t",
      "api_key" => "k",
      "password" => "p",
      "id" => "42",
      "name" => "Spring campaign",
      "Message" => "{\"mail\":{\"destination\":[\"a@b.c\"]}}"
    }

    filtered = Phoenix.Logger.filter_values(params)

    assert filtered["contact"]["email"] == "[FILTERED]"
    assert filtered["contact"]["data"] == "[FILTERED]"
    assert filtered["contact"]["first_name"] == "[FILTERED]"
    assert filtered["Message"] == "[FILTERED]"
    assert filtered["name"] == "Spring campaign"
    assert filtered["token"] == "[FILTERED]"
    assert filtered["api_key"] == "[FILTERED]"
    assert filtered["password"] == "[FILTERED]"
    assert filtered["id"] == "42"
  end
end
