using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.IdentityService.Services;
using WorkSpaceManager.Shared.Models;
using Xunit;

namespace WorkSpaceManager.IdentityService.UnitTests;

public class JwtServiceTests
{
    private const string Issuer = "issuer-pruebas";
    private const string Audience = "audience-pruebas";

    private static JwtService CreateService(int expirationMinutes = 60)
    {
        var configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["JWT:Secret"] = new string('k', 64),
                ["JWT:Issuer"] = Issuer,
                ["JWT:Audience"] = Audience,
                ["JWT:AccessTokenExpirationMinutes"] = expirationMinutes.ToString()
            })
            .Build();

        return new JwtService(configuration, null!, NullLogger<JwtService>.Instance);
    }

    private static User CreateUser() => new()
    {
        Id = Guid.NewGuid(),
        TenantId = Guid.NewGuid(),
        Email = "ana@alpha-bank.test",
        FirstName = "Ana",
        LastName = "Pérez",
        EmployeeId = "E-001"
    };

    private static JwtSecurityToken Read(string token) => new JwtSecurityTokenHandler().ReadJwtToken(token);

    [Fact]
    public async Task AccessToken_IncludesUserIdentityClaims()
    {
        var user = CreateUser();

        var token = Read(await CreateService().GenerateAccessTokenAsync(user, new List<string>()));

        Assert.Equal(user.Id.ToString(), token.Subject);
        Assert.Contains(token.Claims, c => c.Type == JwtRegisteredClaimNames.Email && c.Value == user.Email);
        Assert.Contains(token.Claims, c => c.Type == "tenant_id" && c.Value == user.TenantId.ToString());
        Assert.Contains(token.Claims, c => c.Type == "employee_id" && c.Value == user.EmployeeId);
    }

    [Fact]
    public async Task AccessToken_IncludesOneClaimPerRole()
    {
        var roles = new List<string> { "Admin", "Employee" };

        var token = Read(await CreateService().GenerateAccessTokenAsync(CreateUser(), roles));

        var tokenRoles = token.Claims.Where(c => c.Type == ClaimTypes.Role).Select(c => c.Value);
        Assert.Equal(roles, tokenRoles);
    }

    [Fact]
    public async Task AccessToken_UsesConfiguredIssuerAudienceAndExpiration()
    {
        var before = DateTime.UtcNow;

        var token = Read(await CreateService(expirationMinutes: 15).GenerateAccessTokenAsync(CreateUser(), new List<string>()));

        Assert.Equal(Issuer, token.Issuer);
        Assert.Contains(Audience, token.Audiences);
        Assert.InRange(token.ValidTo, before.AddMinutes(14), before.AddMinutes(16));
    }

    [Fact]
    public async Task RefreshToken_Is64RandomBytes()
    {
        var service = CreateService();

        var first = await service.GenerateRefreshTokenAsync();
        var second = await service.GenerateRefreshTokenAsync();

        Assert.Equal(64, Convert.FromBase64String(first).Length);
        Assert.NotEqual(first, second);
    }
}
