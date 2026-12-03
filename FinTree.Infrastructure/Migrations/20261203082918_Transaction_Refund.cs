using System;
using Microsoft.EntityFrameworkCore.Migrations;

#nullable disable

namespace FinTree.Infrastructure.Migrations
{
    /// <inheritdoc />
    public partial class Transaction_Refund : Migration
    {
        /// <inheritdoc />
        protected override void Up(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.AddColumn<Guid>(
                name: "RefundOfTransactionId",
                table: "Transactions",
                type: "uuid",
                nullable: true);

            migrationBuilder.CreateTable(
                name: "TelegramMessageLinks",
                columns: table => new
                {
                    Id = table.Column<Guid>(type: "uuid", nullable: false),
                    UserId = table.Column<Guid>(type: "uuid", nullable: false),
                    ChatId = table.Column<long>(type: "bigint", nullable: false),
                    MessageId = table.Column<int>(type: "integer", nullable: false),
                    TransactionId = table.Column<Guid>(type: "uuid", nullable: false),
                    LineNumber = table.Column<int>(type: "integer", nullable: false),
                    CreatedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: false),
                    UpdatedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    DeletedAt = table.Column<DateTimeOffset>(type: "timestamp with time zone", nullable: true),
                    IsDeleted = table.Column<bool>(type: "boolean", nullable: false)
                },
                constraints: table =>
                {
                    table.PrimaryKey("PK_TelegramMessageLinks", x => x.Id);
                    table.ForeignKey(
                        name: "FK_TelegramMessageLinks_AspNetUsers_UserId",
                        column: x => x.UserId,
                        principalTable: "AspNetUsers",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                    table.ForeignKey(
                        name: "FK_TelegramMessageLinks_Transactions_TransactionId",
                        column: x => x.TransactionId,
                        principalTable: "Transactions",
                        principalColumn: "Id",
                        onDelete: ReferentialAction.Cascade);
                });

            migrationBuilder.CreateIndex(
                name: "IX_Transactions_RefundOfTransactionId",
                table: "Transactions",
                column: "RefundOfTransactionId",
                filter: "\"RefundOfTransactionId\" IS NOT NULL");

            migrationBuilder.CreateIndex(
                name: "IX_TelegramMessageLinks_ChatId_MessageId",
                table: "TelegramMessageLinks",
                columns: new[] { "ChatId", "MessageId" });

            migrationBuilder.CreateIndex(
                name: "IX_TelegramMessageLinks_TransactionId",
                table: "TelegramMessageLinks",
                column: "TransactionId");

            migrationBuilder.CreateIndex(
                name: "IX_TelegramMessageLinks_UserId",
                table: "TelegramMessageLinks",
                column: "UserId");

            migrationBuilder.AddForeignKey(
                name: "FK_Transactions_Transactions_RefundOfTransactionId",
                table: "Transactions",
                column: "RefundOfTransactionId",
                principalTable: "Transactions",
                principalColumn: "Id",
                onDelete: ReferentialAction.Restrict);
        }

        /// <inheritdoc />
        protected override void Down(MigrationBuilder migrationBuilder)
        {
            migrationBuilder.DropForeignKey(
                name: "FK_Transactions_Transactions_RefundOfTransactionId",
                table: "Transactions");

            migrationBuilder.DropTable(
                name: "TelegramMessageLinks");

            migrationBuilder.DropIndex(
                name: "IX_Transactions_RefundOfTransactionId",
                table: "Transactions");

            migrationBuilder.DropColumn(
                name: "RefundOfTransactionId",
                table: "Transactions");
        }
    }
}
