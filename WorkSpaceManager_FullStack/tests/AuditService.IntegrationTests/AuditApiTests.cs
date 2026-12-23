using System.Net;
using Microsoft.AspNetCore.Mvc.Testing;
using Xunit;

namespace WorkSpaceManager.AuditService.IntegrationTests;

public class AuditApiTests : IClassFixture<WebApplicationFactory<Program>>
{
    private readonly HttpClient _client;

    public AuditApiTests(WebApplicationFactory<Program> factory)
    {
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task Liveness_ReturnsAlive()
    {
        var response = await _client.GetAsync("/api/health/live");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Contains("Alive", await response.Content.ReadAsStringAsync());
    }

    [Theory]
    [InlineData("/api/audit/logs")]
    [InlineData("/api/audit/statistics")]
    public async Task AuditData_WithoutToken_ReturnsUnauthorized(string path)
    {
        var response = await _client.GetAsync(path);

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }
}
