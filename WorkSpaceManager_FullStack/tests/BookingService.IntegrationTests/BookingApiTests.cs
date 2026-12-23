using System.Net;
using Microsoft.AspNetCore.Hosting;
using Microsoft.AspNetCore.Mvc.Testing;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.DependencyInjection.Extensions;
using WorkSpaceManager.BookingService.Data;
using Xunit;

namespace WorkSpaceManager.BookingService.IntegrationTests;

public class BookingApiFactory : WebApplicationFactory<Program>
{
    protected override void ConfigureWebHost(IWebHostBuilder builder)
    {
        builder.ConfigureServices(services =>
        {
            services.RemoveAll<DbContextOptions<BookingDbContext>>();
            services.AddDbContext<BookingDbContext>(options => options.UseInMemoryDatabase("booking-api"));
        });
    }
}

public class BookingApiTests : IClassFixture<BookingApiFactory>
{
    private readonly HttpClient _client;

    public BookingApiTests(BookingApiFactory factory)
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
        var response = await _client.GetAsync("/api/bookings/my-bookings");

        Assert.Equal(HttpStatusCode.Unauthorized, response.StatusCode);
    }
}
