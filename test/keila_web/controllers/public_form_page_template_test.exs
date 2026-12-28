defmodule KeilaWeb.PublicFormPageTemplateTest do
  use KeilaWeb.ConnCase
  alias Keila.Contacts
  @endpoint KeilaWeb.Endpoint

  @page """
  <html><head><title>{{ title }}</title><style>{{ styles }}</style></head>
  <body class="page-{{ page }}"><h2>Custom {{ form.name }}</h2>{{ content }}</body></html>
  """

  defp form_with_page_template(project, template_attrs \\ []) do
    template =
      insert!(
        :template,
        Keyword.merge(
          [project_id: project.id, type: :form, html_body: @page, styles: ".x{color:red}"],
          template_attrs
        )
      )

    form =
      insert!(:contacts_form,
        project_id: project.id,
        settings: %{captcha_required: false, page_template_id: template.id}
      )

    {form, template}
  end

  @tag :public_form_controller
  test "renders the form inside the page template", %{conn: conn} do
    {conn, project} = with_login_and_project(conn)
    {form, _template} = form_with_page_template(project)

    response = conn |> get(Routes.public_form_path(conn, :show, form.id)) |> html_response(200)

    assert response =~ ~s(class="page-form")
    assert response =~ "Custom #{form.name}"
    assert response =~ ".x{color:red}"
    assert response =~ ~s(name="contact[email]")
    refute response =~ "/css/app.css"
  end

  @tag :public_form_controller
  test "renders the success page inside the page template", %{conn: conn} do
    {conn, project} = with_login_and_project(conn)
    {form, _template} = form_with_page_template(project)
    params = params(:contact, project_id: project.id)

    response =
      conn
      |> post(Routes.public_form_path(conn, :submit, form.id), contact: params)
      |> html_response(200)

    assert response =~ ~s(class="page-success")
    assert response =~ "Thank you"
    assert [_contact] = Contacts.get_project_contacts(project.id)
  end

  @tag :public_form_controller
  test "ignores a page template from another project", %{conn: conn} do
    {conn, project} = with_login_and_project(conn)
    other_project = insert!(:project, group_id: project.group_id)
    {form, _template} = form_with_page_template(project, project_id: other_project.id)

    response = conn |> get(Routes.public_form_path(conn, :show, form.id)) |> html_response(200)

    refute response =~ "Custom #{form.name}"
    assert response =~ "/css/app.css"
  end

  @tag :public_form_controller
  test "falls back to the default page when the template is invalid", %{conn: conn} do
    {conn, project} = with_login_and_project(conn)
    {form, _template} = form_with_page_template(project, html_body: "{% if %}")

    response = conn |> get(Routes.public_form_path(conn, :show, form.id)) |> html_response(200)

    assert response =~ ~r{#{form.name}\s*</h1>}
    assert response =~ "/css/app.css"
  end

  test "form templates are hidden from email template lists" do
    project = insert!(:project, group: insert!(:group))
    email_template = insert!(:template, project_id: project.id, type: :html)
    form_template = insert!(:template, project_id: project.id, type: :form)

    assert [%{id: id}] = Keila.Templates.get_project_templates(project.id)
    assert id == email_template.id

    form_template_id = form_template.id

    assert [%{id: ^form_template_id}] =
             Keila.Templates.get_project_templates(project.id, type: :form)
  end
end
