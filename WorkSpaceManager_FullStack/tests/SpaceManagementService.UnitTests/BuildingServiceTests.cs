using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.Shared.Models;
using WorkSpaceManager.SpaceManagementService.Data;
using WorkSpaceManager.SpaceManagementService.Services;
using Xunit;

namespace WorkSpaceManager.SpaceManagementService.UnitTests;

public class BuildingServiceTests
{
    private static readonly Guid TenantId = Guid.NewGuid();

    private readonly SpaceDbContext _context = new(
        new DbContextOptionsBuilder<SpaceDbContext>().UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);

    private BuildingService Service => new(_context, NullLogger<BuildingService>.Instance);

    private Building AddBuilding(params Floor[] floors)
    {
        var building = new Building { TenantId = TenantId, Name = "Sede", Floors = floors.ToList() };
        _context.Buildings.Add(building);
        _context.SaveChanges();
        return building;
    }

    [Fact]
    public async Task Building_IsOnlyVisibleForItsTenant()
    {
        var building = AddBuilding();

        Assert.True((await Service.GetBuildingByIdAsync(building.Id, TenantId)).Success);
        Assert.False((await Service.GetBuildingByIdAsync(building.Id, Guid.NewGuid())).Success);
    }

    [Fact]
    public async Task BuildingWithFloors_CannotBeDeleted()
    {
        var building = AddBuilding(new Floor { TenantId = TenantId, Name = "Planta 1" });

        Assert.False((await Service.DeleteBuildingAsync(building.Id, TenantId)).Success);
    }

    [Fact]
    public async Task DeletedBuilding_IsNoLongerReturned()
    {
        var building = AddBuilding();

        Assert.True((await Service.DeleteBuildingAsync(building.Id, TenantId)).Success);
        Assert.False((await Service.GetBuildingByIdAsync(building.Id, TenantId)).Success);
    }
}
