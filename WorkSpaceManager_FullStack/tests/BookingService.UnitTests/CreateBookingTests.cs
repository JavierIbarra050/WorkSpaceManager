using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using WorkSpaceManager.BookingService.Data;
using WorkSpaceManager.Shared.DTOs;
using WorkSpaceManager.Shared.Models;
using Xunit;
using Service = WorkSpaceManager.BookingService.Services.BookingService;

namespace WorkSpaceManager.BookingService.UnitTests;

public class CreateBookingTests
{
    private static readonly Guid TenantId = Guid.NewGuid();
    private static readonly Guid UserId = Guid.NewGuid();
    private static readonly Guid DeskId = Guid.NewGuid();

    private static Service CreateServiceWithDesk()
    {
        var options = new DbContextOptionsBuilder<BookingDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;
        var context = new BookingDbContext(options);
        var building = new Building { TenantId = TenantId, Name = "Sede" };
        var floor = new Floor { TenantId = TenantId, Name = "Planta 1", Building = building };
        context.Desks.Add(new Desk { Id = DeskId, TenantId = TenantId, DeskNumber = "A-01", Floor = floor });
        context.SaveChanges();

        return new Service(context, NullLogger<Service>.Instance);
    }

    private static CreateBookingRequest DeskRequest(int startHour, int endHour) => new()
    {
        DeskId = DeskId,
        BookingDate = new DateTime(2027, 1, 11),
        StartTime = TimeSpan.FromHours(startHour),
        EndTime = TimeSpan.FromHours(endHour)
    };

    [Fact]
    public async Task FreeDesk_IsBooked()
    {
        var result = await CreateServiceWithDesk().CreateBookingAsync(UserId, TenantId, DeskRequest(9, 11));

        Assert.True(result.Success, result.Message);
    }

    [Fact]
    public async Task EndBeforeStart_IsRejected()
    {
        var result = await CreateServiceWithDesk().CreateBookingAsync(UserId, TenantId, DeskRequest(11, 9));

        Assert.False(result.Success);
    }

    [Theory]
    [InlineData(10, 12, false)]
    [InlineData(11, 13, true)]
    public async Task SecondBooking_IsAcceptedOnlyWithoutOverlap(int startHour, int endHour, bool accepted)
    {
        var service = CreateServiceWithDesk();
        await service.CreateBookingAsync(UserId, TenantId, DeskRequest(9, 11));

        var second = await service.CreateBookingAsync(UserId, TenantId, DeskRequest(startHour, endHour));

        Assert.Equal(accepted, second.Success);
    }

    [Fact]
    public async Task DeskOfAnotherTenant_IsRejected()
    {
        var result = await CreateServiceWithDesk().CreateBookingAsync(UserId, Guid.NewGuid(), DeskRequest(9, 11));

        Assert.False(result.Success);
    }
}
