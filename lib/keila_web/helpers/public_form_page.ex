defmodule KeilaWeb.PublicFormPage do
  @moduledoc """
  Renders public form pages (form, success, double opt-in, confirm, ...)
  inside a project template of type `:form`.

  A form opts in by setting `settings.page_template_id`. The template's
  `html_body` is a Liquid document for the whole page. It gets these assigns:

    * `content` - HTML of the page Keila would show (e.g. the form itself,
      including hidden CSRF, honeypot and captcha fields)
    * `page` - which page is shown: `form`, `success`, `double_opt_in_required`,
      `double_opt_in_failure`, `double_opt_in_cancelled`, `confirm` or `unsubscribe`
    * `title` - page title
    * `styles` - the template's `styles` (custom CSS)
    * `form` - map with `id`, `name`, `intro_text`, `fine_print`, `submit_label`

  Without a page template, or when the template is missing, belongs to
  another project, or fails to render, Keila's default page is used.
  """

  require Logger
  alias Keila.Templates
  alias Keila.Templates.Template
  alias Keila.Mailings.Renderer.LiquidRenderer

  @doc """
  Renders `view_template` from `KeilaWeb.PublicFormView` either inside the
  form's page template or with the default layout.
  """
  @spec render(Plug.Conn.t(), String.t()) :: Plug.Conn.t()
  def render(conn, view_template) do
    form = conn.assigns.form

    with %Template{} = template <- fetch_page_template(form),
         {:ok, html} <- render_in_template(conn, template, view_template) do
      conn
      |> Plug.Conn.put_resp_content_type("text/html")
      |> Plug.Conn.send_resp(conn.status || 200, html)
    else
      _no_template_or_error -> Phoenix.Controller.render(conn, view_template)
    end
  end

  defp fetch_page_template(%{settings: %{page_template_id: id}, project_id: project_id})
       when is_binary(id) do
    case Templates.get_template(id) do
      %Template{type: :form, project_id: ^project_id} = template -> template
      _other -> nil
    end
  end

  defp fetch_page_template(_form), do: nil

  defp render_in_template(conn, template, view_template) do
    form = conn.assigns.form

    content =
      KeilaWeb.PublicFormView
      |> Phoenix.View.render_to_string(view_template, Map.put(conn.assigns, :conn, conn))

    assigns = %{
      "content" => content,
      "page" => page_name(view_template),
      "title" => get_in(conn.private, [:keila_meta, :title]) || form.name,
      "styles" => template.styles || "",
      "form" => %{
        "id" => form.id,
        "name" => form.name,
        "intro_text" => form.settings.intro_text,
        "fine_print" => form.settings.fine_print,
        "submit_label" => form.settings.submit_label
      }
    }

    case LiquidRenderer.render_liquid(template.html_body || "", assigns) do
      {:ok, html} ->
        {:ok, html}

      {:error, reason} ->
        Logger.warning("Form page template #{template.id} failed to render: #{inspect(reason)}")
        :error
    end
  end

  defp page_name("show.html"), do: "form"
  defp page_name(view_template), do: String.replace_suffix(view_template, ".html", "")
end
