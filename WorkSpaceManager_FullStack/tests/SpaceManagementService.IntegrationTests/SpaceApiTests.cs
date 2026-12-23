using System.Net;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using WorkSpaceManager.SpaceManagementService.Data;
using Xunit;

namespace WorkSpaceManager.SpaceManagementService.IntegrationTests;

public class SpaceApiFactory : WebApplicationFactory<Program>
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.ConfigureServices(services =>
        {
            services.RemoveAll<DbContextOptions<SpaceDbContext>>();
            services.AddDbContext<SpaceDbContext>(options => options.UseInMemoryDatabase("space-api"));
        });
    }
}

public class SpaceApiTests : IClassFixture<SpaceApiFactory>
{
    private readonly HttpClient _client;

    public SpaceApiTests(SpaceApiFactory factory)
    {
        _client = factory.CreateClient();
    }

    [Fact]
    public async Task Health_WithReachableDatabase_ReturnsHealthy()
    {
        var response = await _client.GetAsync("/health");

        Assert.Equal(HttpStatusCode.OK, response.StatusCode);
        Assert.Equal("Healthy", await response.Content.ReadAsStringAsync());
    }

    [Fact]
    public async Task ProtectedEndpoint_WithoutToken_ReturnsUnauthorized()
    {
        var response = await _client.GetAsync("/api/buildings");

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }
}
